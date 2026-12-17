
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select renewals_due
from "warehouse"."marts"."renewal_timing"
where renewals_due is null



  
  
      
    ) dbt_internal_test