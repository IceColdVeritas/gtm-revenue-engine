-- funnel and handoffs: one row per step (or SLA), cohort and dimension value (CONTRACT.md 9).
select step, cohort_month, dimension, dimension_value
from {{ ref('funnel') }}
group by all
having count(*) > 1
union all
select sla, cohort_month, dimension, dimension_value
from {{ ref('handoffs') }}
group by all
having count(*) > 1
