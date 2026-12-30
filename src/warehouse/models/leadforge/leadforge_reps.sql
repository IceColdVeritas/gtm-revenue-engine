-- The reps named on leads. leadforge does not say what role a rep has.
select distinct owner_rep_id as rep_id, 'unknown' as role, 'unknown' as team, 'unknown' as region
from {{ source('leadforge', 'leads') }}
