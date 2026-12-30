-- One row per rep, as loaded; the staging layer the marts read.
select * from {{ staging_rows('reps') }}
