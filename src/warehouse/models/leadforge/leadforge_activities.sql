-- Empty: leadforge has no rep roles, so its sales activities prove no SLA.
select
    null::varchar as activity_id,
    null::varchar as contact_id,
    null::varchar as opportunity_id,
    null::varchar as activity_type,
    null::varchar as rep_id,
    null::timestamp as "at"
where false
