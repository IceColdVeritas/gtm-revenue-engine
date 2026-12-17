
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select dimension_value
from "warehouse"."staging"."int_dimension_values"
where dimension_value is null



  
  
      
    ) dbt_internal_test