-- revenue_performance.csv (CONTRACT.md 9): one row per calendar quarter x motion, the funnel of
-- new customers next to the flywheel of the customer base (owner, 2026-12-19). Motion follows the
-- account's segment: `sales` = mid_market and enterprise, `self_serve` = smb (a free smb account
-- that sales converts stays in self_serve, owner 2026-12-19).
--
-- Funnel part. Volumes count the step entries of int_entries whose cohort month lies in the
-- quarter; a rate is the step's cohort conversion (converted / entered), filled only when every
-- month of the quarter is mature. Opportunities and their win rate count `new` opportunities
-- only: expansion belongs to the flywheel. Won, the self-serve / sales split, new ARR and the
-- average deal and the median sales cycle (created to closed, in days) count the won `new` terms that start in the quarter (a new term starts on its
-- close date), so new ARR equals arr_bridge's new_arr summed over the quarter.
--
-- Flywheel part. arr_bridge's definitions (CONTRACT.md 9) per motion over the quarter: start ARR
-- on the day before its first month, end ARR on its last day, the changes in between; so
-- start + new + expansion - contraction - churn = end. Expansion keeps its two paths: mid-term
-- (path 1, won expansion opportunities) and at renewal (path 2, Expanded renewals).
--
-- Flags: a mature rate more than 3 standard errors sqrt(p(1-p)/n) outside its benchmark, n = the
-- step's entries (the p-chart rule, NIST/SEMATECH e-Handbook of Statistical Methods 6.3.3.2).
-- Benchmarks, vendor figures read 2026-12-18: Lead -> MQL 36-44 % and MQL -> SQL 26-51 % (First
-- Page Sage, B2B SaaS funnel conversion benchmarks); trial -> paid 18.2 % (First Page Sage, quoted
-- by Flint). MQL -> SQL is flagged for sales only: smb's MQLs that reach SQL are free accounts.
with months as (
    select
        cohort_month as month, month_start, next_month_start, mature,
        strftime(month_start, '%Y') || '-Q' || quarter(month_start)::varchar as quarter
    from {{ ref('int_months') }}
),
quarters as (
    select
        quarter,
        min(month_start) as first_day,
        max(next_month_start) as next_day,
        count(*) = 3 as complete,
        count(*) = 3 and bool_and(mature) as mature
    from months
    group by quarter
),
grid as (
    select q.*, m.motion
    from quarters as q
    cross join (values ('sales'), ('self_serve')) as m(motion)
),

entries as (
    select
        e.step, e.converted, m.quarter,
        case when e.segment = 'smb' then 'self_serve' else 'sales' end as motion,
        o.opportunity_type
    from {{ ref('int_entries') }} as e
    inner join months as m on e.cohort_month = m.month
    left join {{ ref('stg_opportunities') }} as o on e.step = 'C5' and o.opportunity_id = e.entity_id
),
steps as (
    select
        quarter, motion,
        count_if(step = 'C1') as leads,
        count_if(step = 'C1' and converted) as c1_converted,
        count_if(step in ('C2', 'C3')) as mqls,
        count_if(step = 'C2') as c2_entered,
        count_if(step = 'C2' and converted) as c2_converted,
        count_if(step = 'C4') as sqls,
        count_if(step = 'C4' and converted) as c4_converted,
        count_if(step = 'C5' and opportunity_type = 'new') as opportunities,
        count_if(step = 'C5' and opportunity_type = 'new' and converted) as c5_converted,
        count_if(step = 'TP') as trials,
        count_if(step = 'TP' and converted) as tp_converted
    from entries
    group by quarter, motion
),

paid as (
    select
        s.account_id, s.arr, s.term_start, s.term_end, o.opportunity_type, o.motion as opportunity_motion,
        date_diff('day', o.created_at::date, o.closed_at::date) as cycle_days,
        case when a.segment = 'smb' then 'self_serve' else 'sales' end as motion
    from {{ ref('stg_subscriptions') }} as s
    inner join {{ ref('stg_opportunities') }} as o on s.opportunity_id = o.opportunity_id
    inner join {{ ref('stg_accounts') }} as a on s.account_id = a.account_id
    where s.plan <> 'free'
),
renewals as (
    select
        r.motion, r.term_start,
        r.arr - coalesce((select sum(p.arr) from paid as p
                          where p.account_id = r.account_id and p.term_end = r.term_start), 0) as change
    from paid as r
    where r.opportunity_type = 'renewal'
),
churned as (
    select p.motion, p.term_end, p.arr
    from paid as p
    where not exists (select 1 from paid as r
                      where r.account_id = p.account_id and r.opportunity_type = 'renewal' and r.term_start = p.term_end)
),
flywheel as (
    select
        g.quarter, g.motion,
        (select count(*) from paid as p
         where p.motion = g.motion and p.opportunity_type = 'new'
           and p.term_start >= g.first_day and p.term_start < g.next_day) as won,
        (select count(*) from paid as p
         where p.motion = g.motion and p.opportunity_type = 'new' and p.opportunity_motion = 'self_serve'
           and p.term_start >= g.first_day and p.term_start < g.next_day) as won_self_serve,
        (select coalesce(sum(arr), 0) from paid as p
         where p.motion = g.motion and p.opportunity_type = 'new'
           and p.term_start >= g.first_day and p.term_start < g.next_day) as new_arr,
        (select quantile_cont(cycle_days, 0.5) from paid as p
         where p.motion = g.motion and p.opportunity_type = 'new'
           and p.term_start >= g.first_day and p.term_start < g.next_day) as median_cycle_days,
        (select coalesce(sum(arr), 0) from paid as p
         where p.motion = g.motion and p.term_start < g.first_day and g.first_day - interval 1 day < p.term_end) as start_arr,
        (select coalesce(sum(arr), 0) from paid as p
         where p.motion = g.motion and p.opportunity_type = 'expansion'
           and p.term_start >= g.first_day and p.term_start < g.next_day) as expansion_midterm_arr,
        (select coalesce(sum(greatest(change, 0)), 0) from renewals as r
         where r.motion = g.motion and r.term_start >= g.first_day and r.term_start < g.next_day) as expansion_renewal_arr,
        (select coalesce(sum(greatest(-change, 0)), 0) from renewals as r
         where r.motion = g.motion and r.term_start >= g.first_day and r.term_start < g.next_day) as contraction_arr,
        (select coalesce(sum(arr), 0) from churned as c
         where c.motion = g.motion and c.term_end >= g.first_day and c.term_end < g.next_day) as churn_arr,
        (select coalesce(sum(arr), 0) from paid as p
         where p.motion = g.motion and p.term_start < g.next_day and g.next_day - interval 1 day < p.term_end) as end_arr
    from grid as g
),

joined as (
    select
        g.quarter, g.motion, g.complete, g.mature,
        coalesce(s.leads, 0) as leads, coalesce(s.c1_converted, 0) as c1_converted,
        coalesce(s.mqls, 0) as mqls,
        coalesce(s.c2_entered, 0) as c2_entered, coalesce(s.c2_converted, 0) as c2_converted,
        coalesce(s.sqls, 0) as sqls, coalesce(s.c4_converted, 0) as c4_converted,
        coalesce(s.opportunities, 0) as opportunities, coalesce(s.c5_converted, 0) as c5_converted,
        coalesce(s.trials, 0) as trials, coalesce(s.tp_converted, 0) as tp_converted,
        f.won, f.won_self_serve, f.new_arr, f.median_cycle_days, f.start_arr, f.expansion_midterm_arr, f.expansion_renewal_arr,
        f.contraction_arr, f.churn_arr, f.end_arr
    from grid as g
    inner join flywheel as f on g.quarter = f.quarter and g.motion = f.motion
    left join steps as s on g.quarter = s.quarter and g.motion = s.motion
),
rated as (
    select
        *,
        case when mature and leads > 0 then c1_converted / leads end as lead_mql_rate,
        case when mature and c2_entered > 0 then c2_converted / c2_entered end as mql_sql_rate,
        case when mature and sqls > 0 then c4_converted / sqls end as sql_opp_rate,
        case when mature and opportunities > 0 then c5_converted / opportunities end as win_rate,
        case when mature and trials > 0 then tp_converted / trials end as trial_paid_rate
    from joined
),
flagged as (
    select
        *,
        nullif(concat_ws(' ',
            case when lead_mql_rate < 0.36 - 3 * sqrt(0.36 * 0.64 / leads) then 'lead_mql_low'
                 when lead_mql_rate > 0.44 + 3 * sqrt(0.44 * 0.56 / leads) then 'lead_mql_high' end,
            case when motion = 'sales' and mql_sql_rate < 0.26 - 3 * sqrt(0.26 * 0.74 / c2_entered) then 'mql_sql_low'
                 when motion = 'sales' and mql_sql_rate > 0.51 + 3 * sqrt(0.51 * 0.49 / c2_entered) then 'mql_sql_high' end,
            case when trial_paid_rate < 0.182 - 3 * sqrt(0.182 * 0.818 / trials) then 'trial_paid_low'
                 when trial_paid_rate > 0.182 + 3 * sqrt(0.182 * 0.818 / trials) then 'trial_paid_high' end
        ), '') as flags
    from rated
)
select
    quarter,
    motion,
    complete::integer as complete,
    mature::integer as mature,
    leads::bigint as leads,
    round(lead_mql_rate, 4) as lead_mql_rate,
    mqls::bigint as mqls,
    round(mql_sql_rate, 4) as mql_sql_rate,
    sqls::bigint as sqls,
    round(sql_opp_rate, 4) as sql_opp_rate,
    opportunities::bigint as opportunities,
    round(win_rate, 4) as win_rate,
    trials::bigint as trials,
    round(trial_paid_rate, 4) as trial_paid_rate,
    won::bigint as won,
    won_self_serve::bigint as won_self_serve,
    (won - won_self_serve)::bigint as won_sales,
    new_arr::bigint as new_arr,
    case when won > 0 then round(new_arr / won)::bigint end as avg_deal_arr,
    round(median_cycle_days, 2) as median_cycle_days,
    start_arr::bigint as start_arr,
    expansion_midterm_arr::bigint as expansion_midterm_arr,
    expansion_renewal_arr::bigint as expansion_renewal_arr,
    contraction_arr::bigint as contraction_arr,
    churn_arr::bigint as churn_arr,
    end_arr::bigint as end_arr,
    case when start_arr > 0
        then round((start_arr + expansion_midterm_arr + expansion_renewal_arr - contraction_arr - churn_arr) / start_arr, 4) end as nrr,
    case when start_arr > 0 then round((start_arr - contraction_arr - churn_arr) / start_arr, 4) end as grr,
    flags
from flagged
