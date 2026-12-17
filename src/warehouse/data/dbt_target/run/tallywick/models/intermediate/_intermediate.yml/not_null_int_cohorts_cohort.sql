
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select cohort
from "warehouse"."staging"."int_cohorts"
where cohort is null



  
  
      
    ) dbt_internal_test