-- funnel and handoffs: one row per step (or SLA), cohort and dimension value (CONTRACT.md 9).
select step, cohort_month, dimension, dimension_value
from "warehouse"."marts"."funnel"
group by all
having count(*) > 1
union all
select sla, cohort_month, dimension, dimension_value
from "warehouse"."marts"."handoffs"
group by all
having count(*) > 1