-- One row per invoice, as loaded; the staging layer the marts read.
select * from "warehouse"."raw"."invoices"