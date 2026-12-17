
    

    create  table
      "warehouse"."marts"."handoffs__dbt_tmp"
  
    
    as (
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
    cross join "warehouse"."staging"."int_cohorts" as c
    cross join "warehouse"."staging"."int_dimension_values" as d
),
groups as (
    select
        sla, cohort, dimension, dimension_value,
        count(*) as population,
        count_if(delay_days <= sla_days) as met,
        list_sort(list(delay_days)) as delays
    from "warehouse"."staging"."int_entry_groups"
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
    select *, (case
        when len(delays) = 0 then null
        when round(0.5 * (len(delays) - 1), 9) = floor(round(0.5 * (len(delays) - 1), 9))
            then delays[cast(round(0.5 * (len(delays) - 1), 9) as bigint) + 1]
        when isinf(delays[cast(floor(round(0.5 * (len(delays) - 1), 9)) as bigint) + 2])
            then 'infinity'::double
        else delays[cast(floor(round(0.5 * (len(delays) - 1), 9)) as bigint) + 1]
            + (delays[cast(floor(round(0.5 * (len(delays) - 1), 9)) as bigint) + 2]
               - delays[cast(floor(round(0.5 * (len(delays) - 1), 9)) as bigint) + 1])
              * (round(0.5 * (len(delays) - 1), 9) - floor(round(0.5 * (len(delays) - 1), 9)))
    end) as median_delay, (case
        when len(delays) = 0 then null
        when round(0.9 * (len(delays) - 1), 9) = floor(round(0.9 * (len(delays) - 1), 9))
            then delays[cast(round(0.9 * (len(delays) - 1), 9) as bigint) + 1]
        when isinf(delays[cast(floor(round(0.9 * (len(delays) - 1), 9)) as bigint) + 2])
            then 'infinity'::double
        else delays[cast(floor(round(0.9 * (len(delays) - 1), 9)) as bigint) + 1]
            + (delays[cast(floor(round(0.9 * (len(delays) - 1), 9)) as bigint) + 2]
               - delays[cast(floor(round(0.9 * (len(delays) - 1), 9)) as bigint) + 1])
              * (round(0.9 * (len(delays) - 1), 9) - floor(round(0.9 * (len(delays) - 1), 9)))
    end) as p90_delay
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
    case when mature then (case when isinf(median_delay) then null else round(median_delay, 2) end) end as median_delay_days,
    case when mature then (case when isinf(p90_delay) then null else round(p90_delay, 2) end) end as p90_delay_days,
    case when mature and n_population > 0 then (median_delay > sla_days)::integer end as sla_breach
from measured
order by sla_rank, sort_key, dimension_rank, value_rank
    );
    
  