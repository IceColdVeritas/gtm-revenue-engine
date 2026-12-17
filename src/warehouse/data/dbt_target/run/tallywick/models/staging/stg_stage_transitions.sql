
  
  create view "warehouse"."staging"."stg_stage_transitions__dbt_tmp" as (
    -- One row per transition, as loaded; the staging layer the marts read.
select * from "warehouse"."raw"."stage_transitions"
  );
