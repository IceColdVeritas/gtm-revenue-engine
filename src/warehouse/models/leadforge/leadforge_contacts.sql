-- One row per lead, not per person: in leadforge the lead enters the funnel, and one person can have
-- several. The engine has no equal for inbound_marketing, so it keeps its own name.
select
    l.lead_id as contact_id,
    l.account_id,
    null::varchar as first_name,
    null::varchar as last_name,
    p.role_function as persona,
    null::varchar as email,
    case l.lead_source when 'partner_referral' then 'referral' when 'sdr_outbound' then 'outbound'
        when 'inbound_marketing' then 'inbound_marketing' end as channel,
    l.lead_created_at::timestamp as created_at
from {{ source('leadforge', 'leads') }} as l
left join {{ source('leadforge', 'contacts') }} as p on l.contact_id = p.contact_id
