
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with all_values as (

    select
        step as value_field,
        count(*) as n_records

    from "warehouse"."staging"."int_entries"
    group by step

)

select *
from all_values
where value_field not in (
    'C1','C2','C3','C4','C5','C6','C7','TP'
)



  
  
      
    ) dbt_internal_test