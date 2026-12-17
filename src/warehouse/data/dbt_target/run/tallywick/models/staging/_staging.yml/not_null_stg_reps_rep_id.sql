
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select rep_id
from "warehouse"."staging"."stg_reps"
where rep_id is null



  
  
      
    ) dbt_internal_test