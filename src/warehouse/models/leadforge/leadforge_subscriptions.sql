-- One row per subscription. The dataset has no end date; its card says annual pricing, so a term
-- lasts one year. No term ends inside the data, so nothing is concluded from the end date.
select
    s.subscription_id,
    c.account_id,
    c.opportunity_id,
    s.plan_name as plan,
    null::bigint as seats,
    o.arr,
    s.subscription_start_at as term_start,
    (s.subscription_start_at + interval 1 year)::date as term_end,
    s.subscription_status as status
from {{ source('leadforge', 'subscriptions') }} as s
left join {{ source('leadforge', 'customers') }} as c on s.customer_id = c.customer_id
left join {{ ref('leadforge_opportunities') }} as o on c.opportunity_id = o.opportunity_id
