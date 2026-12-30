-- One row per event, as loaded; the staging layer the marts read.
select * from {{ staging_rows('product_events') }}
