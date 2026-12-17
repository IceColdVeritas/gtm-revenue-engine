
    

    create  table
      "warehouse"."marts"."arr_bridge__dbt_tmp"
  
    
    as (
      -- arr_bridge.csv (CONTRACT.md 9): company-wide ARR per month. ARR on day d = the paid terms with
-- term_start <= d < term_end (a free plan is left out). Each change is new, expansion (path 1:
-- add-ons of won expansion opportunities; path 2: the increase of a renewal over the terms it
-- replaces), contraction or churn, applied literally with no netting per account, so
-- start + new + expansion - contraction - churn = end.
with months as (
    select cohort_month as month, month_start, next_month_start,
           (month_start - interval 1 day)::date as last_day_before, (next_month_start - interval 1 day)::date as last_day
    from "warehouse"."staging"."int_months"
),
paid as (
    select s.*, o.opportunity_type
    from "warehouse"."staging"."stg_subscriptions" as s
    inner join "warehouse"."staging"."stg_opportunities" as o on s.opportunity_id = o.opportunity_id
    where s.plan <> 'free'
),
free_accounts as (
    select distinct account_id from "warehouse"."staging"."stg_subscriptions" where plan = 'free'
),
renewals as (
    select
        r.account_id, r.term_start, r.arr,
        r.arr - coalesce((select sum(p.arr) from paid as p
                          where p.account_id = r.account_id and p.term_end = r.term_start), 0) as change
    from paid as r
    where r.opportunity_type = 'renewal'
),
churned as (
    select p.term_end, p.arr
    from paid as p
    where not exists (select 1 from paid as r
                      where r.account_id = p.account_id and r.opportunity_type = 'renewal' and r.term_start = p.term_end)
),
signals as (
    select strftime("at", '%Y-%m') as month,
           count_if(event_type = 'signal_usage_growth') as path1_signals,
           count_if(event_type = 'signal_renewal_usage') as path2_signals
    from "warehouse"."staging"."stg_product_events"
    group by 1
),
bridge as (
    select
        m.month,
        (select coalesce(sum(arr), 0) from paid where term_start <= m.last_day_before and m.last_day_before < term_end) as start_arr,
        (select coalesce(sum(arr), 0) from paid
         where opportunity_type = 'new' and term_start >= m.month_start and term_start < m.next_month_start) as new_arr,
        (select coalesce(sum(p.arr), 0) from paid as p inner join free_accounts as f on p.account_id = f.account_id
         where p.opportunity_type = 'new' and p.term_start >= m.month_start and p.term_start < m.next_month_start) as new_path1_arr,
        (select coalesce(sum(arr), 0) from paid
         where opportunity_type = 'expansion' and term_start >= m.month_start and term_start < m.next_month_start) as expansion_path1_arr,
        (select coalesce(sum(greatest(change, 0)), 0) from renewals
         where term_start >= m.month_start and term_start < m.next_month_start) as expansion_path2_arr,
        (select coalesce(sum(greatest(-change, 0)), 0) from renewals
         where term_start >= m.month_start and term_start < m.next_month_start) as contraction_arr,
        (select coalesce(sum(arr), 0) from churned
         where term_end >= m.month_start and term_end < m.next_month_start) as churn_arr,
        (select coalesce(sum(arr), 0) from paid where term_start <= m.last_day and m.last_day < term_end) as end_arr,
        coalesce(s.path1_signals, 0) as path1_signals,
        coalesce(s.path2_signals, 0) as path2_signals
    from months as m
    left join signals as s on m.month = s.month
)
select
    month,
    start_arr::bigint as start_arr,
    new_arr::bigint as new_arr,
    new_path1_arr::bigint as new_path1_arr,
    (expansion_path1_arr + expansion_path2_arr)::bigint as expansion_arr,
    expansion_path1_arr::bigint as expansion_path1_arr,
    expansion_path2_arr::bigint as expansion_path2_arr,
    contraction_arr::bigint as contraction_arr,
    churn_arr::bigint as churn_arr,
    end_arr::bigint as end_arr,
    case when start_arr > 0
        then round((start_arr + expansion_path1_arr + expansion_path2_arr - contraction_arr - churn_arr) / start_arr, 4) end as nrr,
    case when start_arr > 0 then round((start_arr - contraction_arr - churn_arr) / start_arr, 4) end as grr,
    path1_signals::bigint as path1_signals,
    path2_signals::bigint as path2_signals
from bridge
order by month
    );
    
  