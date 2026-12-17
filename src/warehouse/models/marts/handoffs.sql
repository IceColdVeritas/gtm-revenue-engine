-- handoffs.csv (CONTRACT.md 9): every SLA (H1-H3, R1) x cohort x dimension value. A missing event
-- is infinitely late: it stays in the median and the 90th percentile, and an infinite percentile
-- is written empty.
with slas as (
    select * from (values ('H1', 'C2', 1, 'business', 1), ('H2', 'C4', 3, 'business', 2),
                          ('H3', 'C6', 5, 'business', 3), ('R1', 'C7', 0, 'calendar', 4))
        as t(sla, step, sla_days, day_unit, sla_rank)
),
grid as (
    select s.*, c.cohort, c.mature, c.sort_key, d.dimension, d.dimension_value, d.dimension_rank, d.value_rank
    from slas as s
    cross join {{ ref('int_cohorts') }} as c
    cross join {{ ref('int_dimension_values') }} as d
),
groups as (
    select
        sla, cohort, dimension, dimension_value,
        count(*) as population,
        -- R1 is met only on the day itself (CONTRACT.md 8: "delay = 0", not earlier).
        count_if(case when sla = 'R1' then delay_days = 0 else delay_days <= sla_days end) as met,
        list_sort(list(delay_days)) as delays
    from {{ ref('int_entry_groups') }}
    where sla is not null
    group by sla, cohort, dimension, dimension_value
),
joined as (
    select
        g.*,
        coalesce(x.population, 0) as n_population,
        coalesce(x.met, 0) as n_met,
        coalesce(x.delays, []::double[]) as delays
    from grid as g
    left join groups as x
        on g.sla = x.sla and g.cohort = x.cohort and g.dimension = x.dimension and g.dimension_value = x.dimension_value
),
measured as (
    select *, {{ percentile('delays', 0.5) }} as median_delay, {{ percentile('delays', 0.9) }} as p90_delay
    from joined
)
select
    sla,
    step,
    cohort as cohort_month,
    dimension,
    dimension_value,
    mature::integer as mature,
    sla_days,
    day_unit,
    n_population::bigint as population,
    case when mature then n_met::bigint end as met,
    case when mature and n_population > 0 then round(n_met / n_population, 4) end as met_share,
    case when mature then {{ finite('median_delay', 2) }} end as median_delay_days,
    case when mature then {{ finite('p90_delay', 2) }} end as p90_delay_days,
    case when mature and n_population > 0 then (median_delay > sla_days)::integer end as sla_breach
from measured
