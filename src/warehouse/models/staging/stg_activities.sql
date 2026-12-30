-- One row per activity, as loaded; the staging layer the marts read.
select * from {{ staging_rows('activities') }}
