
  
  create view "warehouse"."staging"."stg_reps__dbt_tmp" as (
    -- One row per rep, as loaded; the staging layer the marts read.
select * from "warehouse"."raw"."reps"
  );
