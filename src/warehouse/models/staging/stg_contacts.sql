-- One row per contact, as loaded; the staging layer the marts read.
select * from {{ staging_rows('contacts') }}
