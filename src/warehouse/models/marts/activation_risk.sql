-- activation_risk.csv (CONTRACT.md 9): accounts won but not activated. One row per account whose
-- first paid term started at least 30 days before as_of with fewer than 3 key actions in
-- [term_start, term_start + 30 days). The row stays when the account activates later.
{% set as_of = "timestamp '" ~ var('as_of') ~ "'" %}
with first_terms as (
    select o.account_id, s.term_start
    from {{ ref('stg_opportunities') }} as o
    inner join {{ ref('stg_subscriptions') }} as s on s.opportunity_id = o.opportunity_id
    where o.opportunity_type = 'new' and o.outcome = 'won'
      and s.term_start + interval 30 day <= {{ as_of }}
    -- An account can win several new deals (outside data, v1.1); only its first term counts.
    qualify row_number() over (partition by o.account_id order by s.term_start, s.subscription_id) = 1
),
key_actions as (
    select account_id, "at" from {{ ref('stg_product_events') }} where event_type = 'key_action'
),
flagged as (
    select
        t.account_id, t.term_start,
        (select k."at" from key_actions as k where k.account_id = t.account_id and k."at" >= t.term_start
         order by k."at" limit 1 offset 2) as activated_at
    from first_terms as t
    where (select count(*) from key_actions as k
           where k.account_id = t.account_id and k."at" >= t.term_start
             and k."at" < t.term_start + interval 30 day) < 3
),
channels as (
    select a.account_id, a.segment, a.region,
           (select c.channel
            from {{ ref('stg_opportunities') }} as o
            inner join {{ ref('stg_contacts') }} as c on o.contact_id = c.contact_id
            where o.account_id = a.account_id and o.opportunity_type = 'new' and o.outcome = 'won'
            order by o.closed_at, o.opportunity_id limit 1) as channel
    from {{ ref('stg_accounts') }} as a
)
select
    f.account_id,
    c.segment,
    c.channel,
    c.region,
    f.term_start,
    (select coalesce(sum(s.arr), 0) from {{ ref('stg_subscriptions') }} as s
     where s.account_id = f.account_id and s.plan <> 'free'
       and s.term_start <= ({{ as_of }} - interval 1 day)::date
       and ({{ as_of }} - interval 1 day)::date < s.term_end)::bigint as current_arr,
    f.activated_at,
    (f.activated_at is null)::integer as still_not_activated
from flagged as f
inner join channels as c on f.account_id = c.account_id
