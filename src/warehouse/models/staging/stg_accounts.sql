-- One row per account, as loaded; the staging layer the marts read.
select * from {{ staging_rows('accounts') }}
