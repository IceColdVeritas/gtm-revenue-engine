-- One row per opportunity, all of them new business. The ARR is the author's estimate; the dataset
-- holds no contract value.
select
    o.opportunity_id,
    l.account_id,
    o.lead_id as contact_id,
    null::varchar as subscription_id,
    'new' as opportunity_type,
    case a.segment when 'mid_market' then 'sales_assisted' when 'enterprise' then 'sales_led' end as motion,
    o.estimated_acv as arr,
    o.created_at::timestamp as created_at,
    o.closed_at::timestamp as closed_at,
    case when o.close_outcome is null then 'open' when o.close_outcome = 'closed_won' then 'won'
        when o.close_outcome = 'closed_lost' then 'lost' end as outcome,
    null::varchar as lost_reason,
    l.owner_rep_id
from {{ source('leadforge', 'opportunities') }} as o
left join {{ source('leadforge', 'leads') }} as l on o.lead_id = l.lead_id
left join {{ ref('leadforge_accounts') }} as a on l.account_id = a.account_id
