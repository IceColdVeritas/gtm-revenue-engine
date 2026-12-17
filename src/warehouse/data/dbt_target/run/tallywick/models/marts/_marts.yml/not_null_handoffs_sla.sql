
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select sla
from "warehouse"."marts"."handoffs"
where sla is null



  
  
      
    ) dbt_internal_test