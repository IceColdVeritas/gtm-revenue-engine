
    
    

select
    cohort as unique_field,
    count(*) as n_records

from "warehouse"."staging"."int_cohorts"
where cohort is not null
group by cohort
having count(*) > 1


