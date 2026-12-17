-- One row per event, as loaded; the staging layer the marts read.
select * from {{ source('raw', 'product_events') }}
