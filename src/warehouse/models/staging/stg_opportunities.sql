-- One row per opportunity, as loaded; the staging layer the marts read.
select * from {{ source('raw', 'opportunities') }}
