
  
  create view "warehouse"."staging"."stg_subscriptions__dbt_tmp" as (
    -- One row per subscription, as loaded; the staging layer the marts read.
select * from "warehouse"."raw"."subscriptions"
  );
