-- The stage changes the dataset's dates prove. Every lead starts as an MQL; its SQL date is the date
-- its opportunity was created. A deal won without an SQL goes straight from mql to closed_won.
with deals as (
    select o.*, l.is_sql, l.owner_rep_id
    from {{ source('leadforge', 'opportunities') }} as o
    inner join {{ source('leadforge', 'leads') }} as l on o.lead_id = l.lead_id
),
changes as (
    select 'contact' as entity_type, lead_id as entity_id, null as from_stage, 'mql' as to_stage,
           lead_created_at as day, owner_rep_id
    from {{ source('leadforge', 'leads') }}
    union all
    select 'contact', lead_id, 'mql', 'sql', created_at, owner_rep_id from deals where is_sql
    union all
    select 'opportunity', opportunity_id, 'sql', 'opportunity', created_at, owner_rep_id from deals where is_sql
    union all
    select 'opportunity', opportunity_id, case when is_sql then 'opportunity' else 'mql' end, close_outcome,
           closed_at, owner_rep_id
    from deals
    where close_outcome is not null
)
select
    'trn_' || lpad((row_number() over (order by day, entity_type, entity_id, to_stage))::varchar, 6, '0') as transition_id,
    entity_type,
    entity_id,
    from_stage,
    to_stage,
    day::timestamp as "at",
    owner_rep_id
from changes
