
  
  create view "warehouse"."staging"."stg_contacts__dbt_tmp" as (
    -- One row per contact, as loaded; the staging layer the marts read.
select * from "warehouse"."raw"."contacts"
  );
