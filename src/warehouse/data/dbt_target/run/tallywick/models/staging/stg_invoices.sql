
  
  create view "warehouse"."staging"."stg_invoices__dbt_tmp" as (
    -- One row per invoice, as loaded; the staging layer the marts read.
select * from "warehouse"."raw"."invoices"
  );
