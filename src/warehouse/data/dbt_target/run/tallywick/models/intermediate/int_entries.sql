
    

    create  table
      "warehouse"."staging"."int_entries__dbt_tmp"
  
    
    as (
      -- One row per cohort entry of each step (CONTRACT.md 8): C1-C7 and TP. For each entry: its
-- dimensions, its conversion time (converted when it is at most cohort_window_days after the
-- entry; TP: 90 days), its recorded exit (time in stage), its ARR by outcome (CONTRACT.md 9) and,
-- for the steps with an SLA, the SLA's event and delay (infinite when there is no event). The marts
-- aggregate this model; none of them reads the staging models again for a step.


with transitions as (select * from "warehouse"."staging"."stg_stage_transitions"),
opportunities as (select * from "warehouse"."staging"."stg_opportunities"),
subscriptions as (select * from "warehouse"."staging"."stg_subscriptions"),
activities as (
    select a.*, r.role
    from "warehouse"."staging"."stg_activities" as a
    inner join "warehouse"."staging"."stg_reps" as r on a.rep_id = r.rep_id
),

contact_rows as (select * from transitions where entity_type = 'contact'),
opportunity_rows as (
    select t.*, o.contact_id, o.account_id, o.opportunity_type, o.motion
    from transitions as t
    inner join opportunities as o on t.entity_id = o.opportunity_id
    where t.entity_type = 'opportunity'
),
account_rows as (select * from transitions where entity_type = 'account'),

-- Dimensions (CONTRACT.md 8): segment and region of the account; channel of the contact, or of
-- the contact on the account's won new opportunity.
contact_dims as (
    select c.contact_id, a.segment, a.region, c.channel
    from "warehouse"."staging"."stg_contacts" as c
    inner join "warehouse"."staging"."stg_accounts" as a on c.account_id = a.account_id
),
account_dims as (
    select
        a.account_id, a.segment, a.region,
        (select arg_min(c.channel, o.closed_at)
         from opportunities as o
         inner join contact_dims as c on o.contact_id = c.contact_id
         where o.account_id = a.account_id and o.opportunity_type = 'new' and o.outcome = 'won') as channel
    from "warehouse"."staging"."stg_accounts" as a
),
opportunity_dims as (
    select o.opportunity_id, d.segment, d.region, coalesce(c.channel, d.channel) as channel
    from opportunities as o
    inner join account_dims as d on o.account_id = d.account_id
    left join contact_dims as c on o.contact_id = c.contact_id
),

-- The new opportunities of a contact, summed by outcome (C1, C3, C4, TP).
contact_arr as (
    select
        contact_id,
        sum(case when outcome = 'open' then arr else 0 end) as open_arr,
        sum(case when outcome = 'won' then arr else 0 end) as won_arr,
        sum(case when outcome = 'lost' then arr else 0 end) as lost_arr
    from opportunities
    where opportunity_type = 'new' and contact_id is not null
    group by contact_id
),

-- C1: a contact's first Lead entry (edge 1); converts by lead -> mql.
first_lead as (
    select entity_id as contact_id, min("at") as entry_at
    from contact_rows
    where from_stage is null and to_stage = 'lead'
    group by entity_id
),
c1 as (
    select
        'C1' as step, e.contact_id as entity_id, e.entry_at,
        (select min(t."at") from contact_rows as t
         where t.entity_id = e.contact_id and t.from_stage = 'lead' and t.to_stage = 'mql'
           and t."at" >= e.entry_at) as converted_at
    from first_lead as e
),

-- C2: the first lead -> mql of a mid_market or enterprise contact, and every "" -> mql (edge 2).
c2_entries as (
    select t.entity_id as contact_id, min(t."at") as entry_at
    from contact_rows as t
    inner join contact_dims as d on t.entity_id = d.contact_id
    where t.from_stage = 'lead' and t.to_stage = 'mql' and d.segment in ('mid_market', 'enterprise')
    group by t.entity_id
    union all
    select entity_id, "at"
    from contact_rows
    where from_stage is null and to_stage = 'mql'
),
c2 as (
    select
        'C2' as step, e.contact_id as entity_id, e.entry_at,
        (select min(t."at") from contact_rows as t
         where t.entity_id = e.contact_id and t.from_stage = 'mql' and t.to_stage = 'sql'
           and t."at" >= e.entry_at) as converted_at,
        lead(e.entry_at) over (partition by e.contact_id order by e.entry_at) as next_entry_at,
        (select min(a."at") from activities as a
         where a.contact_id = e.contact_id and a.role = 'sdr' and a."at" >= e.entry_at) as sla_event_at
    from c2_entries as e
),
c2_arr as (
    select
        c2.entity_id, c2.entry_at,
        coalesce(sum(case when o.outcome = 'open' then o.arr end), 0) as open_arr,
        coalesce(sum(case when o.outcome = 'won' then o.arr end), 0) as won_arr,
        coalesce(sum(case when o.outcome = 'lost' then o.arr end), 0) as lost_arr
    from c2
    left join opportunities as o
        on o.contact_id = c2.entity_id and o.opportunity_type = 'new' and o.created_at >= c2.entry_at
        and (c2.next_entry_at is null or o.created_at < c2.next_entry_at)
    group by c2.entity_id, c2.entry_at
),

-- C3: the first lead -> mql of an smb contact; converts by mql -> closed_won of its opportunity.
c3 as (
    select
        'C3' as step, e.contact_id as entity_id, e.entry_at,
        (select min(o."at") from opportunity_rows as o
         where o.contact_id = e.contact_id and o.from_stage = 'mql' and o.to_stage = 'closed_won'
           and o."at" >= e.entry_at) as converted_at
    from (
        select t.entity_id as contact_id, min(t."at") as entry_at
        from contact_rows as t
        inner join contact_dims as d on t.entity_id = d.contact_id
        where t.from_stage = 'lead' and t.to_stage = 'mql' and d.segment = 'smb'
        group by t.entity_id
    ) as e
),

-- C4: a contact's first SQL entry; converts by sql -> opportunity of its opportunity (H2).
c4 as (
    select
        'C4' as step, e.contact_id as entity_id, e.entry_at,
        (select min(o."at") from opportunity_rows as o
         where o.contact_id = e.contact_id and o.from_stage = 'sql' and o.to_stage = 'opportunity'
           and o."at" >= e.entry_at) as converted_at,
        (select min(o."at") from opportunity_rows as o
         where o.contact_id = e.contact_id and o.from_stage = 'sql' and o.to_stage = 'opportunity') as sla_event_at
    from (
        select entity_id as contact_id, min("at") as entry_at
        from contact_rows
        where to_stage = 'sql'
        group by entity_id
    ) as e
),

-- C5: an opportunity entering `opportunity` (edges 6 and 7); converts by closed_won, exits by
-- closed_won or closed_lost.
c5 as (
    select
        'C5' as step, e.entity_id, e.entry_at,
        (select min(t."at") from opportunity_rows as t
         where t.entity_id = e.entity_id and t.to_stage = 'closed_won') as converted_at,
        (select min(t."at") from opportunity_rows as t
         where t.entity_id = e.entity_id and t.to_stage in ('closed_won', 'closed_lost')) as exit_at
    from (
        select entity_id, min("at") as entry_at
        from opportunity_rows
        where to_stage = 'opportunity'
        group by entity_id
    ) as e
),

-- C6: a new opportunity entering closed_won; converts by its account's closed_won -> onboarded,
-- exits by the account's next row from closed_won (H3: a csm's first meeting, not self-serve).
c6 as (
    select
        'C6' as step, e.entity_id, e.entry_at, e.motion,
        (select min(t."at") from account_rows as t
         where t.entity_id = e.account_id and t.from_stage = 'closed_won' and t.to_stage = 'onboarded'
           and t."at" >= e.entry_at) as converted_at,
        (select min(t."at") from account_rows as t
         where t.entity_id = e.account_id and t.from_stage = 'closed_won' and t."at" >= e.entry_at) as exit_at,
        (select min(a."at") from activities as a
         where a.opportunity_id = e.entity_id and a.activity_type = 'meeting' and a.role = 'csm'
           and a."at" >= e.entry_at) as sla_event_at
    from (
        select entity_id, account_id, motion, min("at") as entry_at
        from opportunity_rows
        where to_stage = 'closed_won' and opportunity_type = 'new'
        group by entity_id, account_id, motion
    ) as e
),

-- C7: every renewal_due entry of an account. Its outcome is the account's next row; the expiring
-- terms end 90 days after the entry date; R1's event is the renewal opportunity of such a term.
c7_entries as (
    select
        entity_id as account_id, "at" as entry_at, ("at"::date + interval 90 day)::date as term_end,
        (select arg_min(t.to_stage, t."at") from account_rows as t
         where t.entity_id = r.entity_id and t.from_stage = 'renewal_due' and t."at" >= r."at") as outcome,
        (select min(t."at") from account_rows as t
         where t.entity_id = r.entity_id and t.from_stage = 'renewal_due' and t."at" >= r."at") as exit_at
    from account_rows as r
    where to_stage = 'renewal_due'
),
c7 as (
    select
        e.*,
        (select sum(s.arr) from subscriptions as s
         where s.account_id = e.account_id and s.plan <> 'free' and s.term_end = e.term_end) as expiring_arr,
        (select min(o.created_at) from opportunities as o
         inner join subscriptions as s on o.subscription_id = s.subscription_id
         where o.opportunity_type = 'renewal' and s.account_id = e.account_id and s.term_end = e.term_end) as renewal_created_at,
        (select sum(n.arr) from opportunities as o
         inner join subscriptions as s on o.subscription_id = s.subscription_id
         inner join subscriptions as n on n.opportunity_id = o.opportunity_id
         where o.opportunity_type = 'renewal' and o.outcome = 'won'
           and s.account_id = e.account_id and s.term_end = e.term_end) as renewal_arr
    from c7_entries as e
),

-- TP: an smb contact whose first Lead entry has a sign_up event at the same time; converts when a
-- new opportunity of the contact reaches closed_won within 90 days of the sign-up.
tp as (
    select
        'TP' as step, e.contact_id as entity_id, e.entry_at,
        (select min(o."at") from opportunity_rows as o
         where o.contact_id = e.contact_id and o.opportunity_type = 'new' and o.to_stage = 'closed_won'
           and o."at" >= e.entry_at) as converted_at
    from first_lead as e
    inner join contact_dims as d on e.contact_id = d.contact_id
    where d.segment = 'smb'
      and exists (select 1 from "warehouse"."staging"."stg_product_events" as p
                  where p.contact_id = e.contact_id and p.event_type = 'sign_up' and p."at" = e.entry_at)
),

contact_steps as (
    select step, entity_id, entry_at, converted_at, converted_at as exit_at, null::timestamp as sla_event_at from c1
    union all
    select step, entity_id, entry_at, converted_at, converted_at, null from c3
    union all
    select step, entity_id, entry_at, converted_at, converted_at, sla_event_at from c4
    union all
    select step, entity_id, entry_at, converted_at, converted_at, null from tp
),

entries as (
    select
        s.step, s.entity_id, s.entry_at, s.converted_at, s.exit_at,
        d.segment, d.region, d.channel,
        coalesce(a.open_arr, 0) as open_arr, coalesce(a.won_arr, 0) as won_arr, coalesce(a.lost_arr, 0) as lost_arr,
        case when s.step = 'C4' and s.sla_event_at is not null then 'H2' end as sla,
        s.sla_event_at,
        null::date as term_end, null::timestamp as renewal_created_at
    from contact_steps as s
    inner join contact_dims as d on s.entity_id = d.contact_id
    left join contact_arr as a on s.entity_id = a.contact_id
    union all
    select
        c2.step, c2.entity_id, c2.entry_at, c2.converted_at, c2.converted_at,
        d.segment, d.region, d.channel,
        a.open_arr, a.won_arr, a.lost_arr,
        'H1', c2.sla_event_at, null, null
    from c2
    inner join contact_dims as d on c2.entity_id = d.contact_id
    inner join c2_arr as a on c2.entity_id = a.entity_id and c2.entry_at = a.entry_at
    union all
    select
        x.step, x.entity_id, x.entry_at, x.converted_at, x.exit_at,
        d.segment, d.region, d.channel,
        case when o.outcome = 'open' then o.arr else 0 end,
        case when o.outcome = 'won' then o.arr else 0 end,
        case when o.outcome = 'lost' then o.arr else 0 end,
        case when x.step = 'C6' and x.motion <> 'self_serve' then 'H3' end,
        x.sla_event_at, null, null
    from (
        select step, entity_id, entry_at, converted_at, exit_at, null as motion, null::timestamp as sla_event_at from c5
        union all
        select step, entity_id, entry_at, converted_at, exit_at, motion, sla_event_at from c6
    ) as x
    inner join opportunities as o on x.entity_id = o.opportunity_id
    inner join opportunity_dims as d on x.entity_id = d.opportunity_id
    union all
    select
        'C7', c7.account_id, c7.entry_at,
        case when c7.outcome in ('renewed', 'expanded') then c7.exit_at end,
        c7.exit_at,
        d.segment, d.region, d.channel,
        case when c7.outcome is null then coalesce(c7.expiring_arr, 0) else 0 end,
        case when c7.outcome in ('renewed', 'expanded') then coalesce(c7.renewal_arr, 0) else 0 end,
        case when c7.outcome = 'churned' then coalesce(c7.expiring_arr, 0) else 0 end,
        'R1', c7.renewal_created_at, c7.term_end, c7.renewal_created_at
    from c7
    inner join account_dims as d on c7.account_id = d.account_id
)

select
    step,
    entity_id,
    entry_at,
    strftime(entry_at, '%Y-%m') as cohort_month,
    segment,
    region,
    channel,
    coalesce(converted_at <= entry_at + to_days(case when step = 'TP' then 90 else 90 end), false) as converted,
    case when exit_at is not null then epoch(exit_at - entry_at) / 86400.0 end as days_in_stage,
    open_arr::bigint as open_arr,
    won_arr::bigint as won_arr,
    lost_arr::bigint as lost_arr,
    sla,
    case sla when 'H1' then 1 when 'H2' then 3 when 'H3' then 5 when 'R1' then 0 end as sla_days,
    case
        when sla is null then null
        when sla_event_at is null then 'infinity'::double
        when sla = 'R1' then datediff('day', entry_at::date, sla_event_at::date)::double
        else (greatest((floor(datediff('day', date '1970-01-05', (sla_event_at)::date) / 7) * 5
     + least(((datediff('day', date '1970-01-05', (sla_event_at)::date) % 7) + 7) % 7 + 1, 5)) - (floor(datediff('day', date '1970-01-05', (entry_at)::date) / 7) * 5
     + least(((datediff('day', date '1970-01-05', (entry_at)::date) % 7) + 7) % 7 + 1, 5)), 0))::double
    end as delay_days,
    term_end,
    renewal_created_at
from entries
    );
    
  