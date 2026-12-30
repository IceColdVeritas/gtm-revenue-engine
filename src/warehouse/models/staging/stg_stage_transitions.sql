-- One row per transition, as loaded; the staging layer the marts read.
select * from {{ staging_rows('stage_transitions') }}
