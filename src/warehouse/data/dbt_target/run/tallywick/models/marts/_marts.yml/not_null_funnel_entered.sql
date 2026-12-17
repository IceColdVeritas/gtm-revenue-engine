
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select entered
from "warehouse"."marts"."funnel"
where entered is null



  
  
      
    ) dbt_internal_test