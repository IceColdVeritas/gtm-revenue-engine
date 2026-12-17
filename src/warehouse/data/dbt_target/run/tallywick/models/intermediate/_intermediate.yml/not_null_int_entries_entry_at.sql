
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select entry_at
from "warehouse"."staging"."int_entries"
where entry_at is null



  
  
      
    ) dbt_internal_test