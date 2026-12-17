
    

    create  table
      "warehouse"."staging"."int_cohorts__dbt_tmp"
  
    
    as (
      -- The cohorts of the marts: every month, and `all` (mature by definition, CONTRACT.md 9).
select cohort_month as cohort, mature, month_start as sort_key from "warehouse"."staging"."int_months"
union all
select 'all', true, date '9999-12-31'
    );
    
  