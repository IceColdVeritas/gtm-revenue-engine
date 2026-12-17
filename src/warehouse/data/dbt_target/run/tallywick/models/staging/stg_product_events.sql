
  
  create view "warehouse"."staging"."stg_product_events__dbt_tmp" as (
    -- One row per event, as loaded; the staging layer the marts read.
select * from "warehouse"."raw"."product_events"
  );
