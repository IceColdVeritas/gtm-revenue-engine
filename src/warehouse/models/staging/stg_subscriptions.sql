-- One row per subscription, as loaded; the staging layer the marts read.
select * from {{ staging_rows('subscriptions') }}
