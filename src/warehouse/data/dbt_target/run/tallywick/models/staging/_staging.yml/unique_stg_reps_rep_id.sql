
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

select
    rep_id as unique_field,
    count(*) as n_records

from "warehouse"."staging"."stg_reps"
where rep_id is not null
group by rep_id
having count(*) > 1



  
  
      
    ) dbt_internal_test