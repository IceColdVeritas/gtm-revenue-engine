-- One row per transition, as loaded; the staging layer the marts read.
select * from {{ source('raw', 'stage_transitions') }}
