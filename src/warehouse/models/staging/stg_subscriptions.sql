-- One row per subscription, as loaded; the staging layer the marts read.
select * from {{ source('raw', 'subscriptions') }}
