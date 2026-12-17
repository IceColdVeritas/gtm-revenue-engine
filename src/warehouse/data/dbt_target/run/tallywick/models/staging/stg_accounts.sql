
  
  create view "warehouse"."staging"."stg_accounts__dbt_tmp" as (
    -- One row per account, as loaded; the staging layer the marts read.
select * from "warehouse"."raw"."accounts"
  );
