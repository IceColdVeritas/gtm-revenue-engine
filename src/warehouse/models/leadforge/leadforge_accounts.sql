-- One row per account of leadforge. It gives a size band, not a head count, so employees stays empty.
select
    account_id,
    company_name as name,
    case employee_band
        when '200-499' then 'mid_market' when '500-999' then 'mid_market'
        when '1000-1999' then 'enterprise' when '2000+' then 'enterprise'
    end as segment,
    null::bigint as employees,
    industry,
    case region when 'US' then 'na' when 'UK' then 'emea' end as region,
    created_at::timestamp as created_at
from {{ source('leadforge', 'accounts') }}
