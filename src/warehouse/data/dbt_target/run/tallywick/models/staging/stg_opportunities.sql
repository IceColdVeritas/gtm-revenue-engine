
  
  create view "warehouse"."staging"."stg_opportunities__dbt_tmp" as (
    -- One row per opportunity, as loaded; the staging layer the marts read.
select * from "warehouse"."raw"."opportunities"
  );
