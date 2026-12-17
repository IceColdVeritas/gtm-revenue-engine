
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

select
    dimension_value as unique_field,
    count(*) as n_records

from "warehouse"."staging"."int_dimension_values"
where dimension_value is not null
group by dimension_value
having count(*) > 1



  
  
      
    ) dbt_internal_test