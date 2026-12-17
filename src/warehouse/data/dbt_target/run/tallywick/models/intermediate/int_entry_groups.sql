
    

    create  table
      "warehouse"."staging"."int_entry_groups__dbt_tmp"
  
    
    as (
      -- Each cohort entry once per group it counts in (CONTRACT.md 9): its cohort month and, when that
-- month is mature, the pooled cohort `all`; times each dimension (all, segment, channel, region,
-- segment_region).
with by_cohort as (
    select e.*, unnest(case when m.mature then [e.cohort_month, 'all'] else [e.cohort_month] end) as cohort
    from "warehouse"."staging"."int_entries" as e
    inner join "warehouse"."staging"."int_months" as m on e.cohort_month = m.cohort_month
)
select
    by_cohort.*,
    unnest(['all', 'segment', 'channel', 'region', 'segment_region']) as dimension,
    unnest(['all', segment, channel, region, segment || '|' || region]) as dimension_value
from by_cohort
    );
    
  