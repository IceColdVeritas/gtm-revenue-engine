
    
    

select
    transition_id as unique_field,
    count(*) as n_records

from "warehouse"."staging"."stg_stage_transitions"
where transition_id is not null
group by transition_id
having count(*) > 1


