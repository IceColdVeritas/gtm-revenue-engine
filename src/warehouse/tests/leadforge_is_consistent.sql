-- Facts the adapter relies on that no single column shows; each row is a broken one (review C27).
{{ config(enabled=var('source', 'generator') == 'leadforge') }}
select 'a won deal without exactly one subscription' as problem, o.opportunity_id as id
from {{ ref('leadforge_opportunities') }} as o
where (select count(*) from {{ ref('leadforge_subscriptions') }} as s where s.opportunity_id = o.opportunity_id)
    <> (case when o.outcome = 'won' then 1 else 0 end)
union all
select 'a customer on another account than its lead', s.subscription_id
from {{ ref('leadforge_subscriptions') }} as s
inner join {{ ref('leadforge_opportunities') }} as o on s.opportunity_id = o.opportunity_id
where s.account_id <> o.account_id
union all
select 'two deals for one lead', contact_id
from {{ ref('leadforge_opportunities') }} group by contact_id having count(*) > 1
union all
select 'a deal closed before it was created', opportunity_id
from {{ ref('leadforge_opportunities') }} where closed_at < created_at
union all
select 'an outcome without a date, or a date without an outcome', opportunity_id
from {{ ref('leadforge_opportunities') }} where (outcome = 'open') <> (closed_at is null)
union all
select 'a lead that does not say whether it is an SQL', lead_id
from {{ source('leadforge', 'leads') }} where is_sql is null
