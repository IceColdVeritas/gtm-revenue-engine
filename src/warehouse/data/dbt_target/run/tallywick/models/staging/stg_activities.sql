
  
  create view "warehouse"."staging"."stg_activities__dbt_tmp" as (
    -- One row per activity, as loaded; the staging layer the marts read.
select * from "warehouse"."raw"."activities"
  );
