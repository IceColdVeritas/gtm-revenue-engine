-- One row per account, as loaded; the staging layer the marts read.
select * from {{ source('raw', 'accounts') }}
