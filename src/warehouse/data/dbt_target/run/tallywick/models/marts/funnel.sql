
    

    create  table
      "warehouse"."marts"."funnel__dbt_tmp"
  
    
    as (
      -- funnel.csv (CONTRACT.md 9): every step C1-C7 and TP x cohort x dimension value. Entered and ARR
-- always; converted, the rate and the days only for mature cohorts.
with steps as (
    select * from (values ('C1', 1), ('C2', 2), ('C3', 3), ('C4', 4), ('C5', 5), ('C6', 6), ('C7', 7), ('TP', 8))
        as t(step, step_rank)
),
grid as (
    select s.step, s.step_rank, c.cohort, c.mature, c.sort_key, d.dimension, d.dimension_value, d.dimension_rank, d.value_rank
    from steps as s
    cross join "warehouse"."staging"."int_cohorts" as c
    cross join "warehouse"."staging"."int_dimension_values" as d
),
groups as (
    select
        step, cohort, dimension, dimension_value,
        count(*) as entered,
        count_if(converted) as converted,
        list_sort(list(days_in_stage) filter (where days_in_stage is not null)) as days,
        sum(open_arr) as open_arr,
        sum(won_arr) as won_arr,
        sum(lost_arr) as lost_arr
    from "warehouse"."staging"."int_entry_groups"
    group by step, cohort, dimension, dimension_value
),
joined as (
    select
        g.*,
        coalesce(x.entered, 0) as n_entered,
        coalesce(x.converted, 0) as n_converted,
        coalesce(x.days, []::double[]) as days,
        coalesce(x.open_arr, 0) as n_open_arr,
        coalesce(x.won_arr, 0) as n_won_arr,
        coalesce(x.lost_arr, 0) as n_lost_arr
    from grid as g
    left join groups as x
        on g.step = x.step and g.cohort = x.cohort and g.dimension = x.dimension and g.dimension_value = x.dimension_value
)
select
    step,
    cohort as cohort_month,
    dimension,
    dimension_value,
    mature::integer as mature,
    n_entered::bigint as entered,
    case when mature then n_converted::bigint end as converted,
    case when mature and n_entered > 0 then round(n_converted / n_entered, 4) end as conversion_rate,
    case when mature then round((case
        when len(days) = 0 then null
        when round(0.5 * (len(days) - 1), 9) = floor(round(0.5 * (len(days) - 1), 9))
            then days[cast(round(0.5 * (len(days) - 1), 9) as bigint) + 1]
        when isinf(days[cast(floor(round(0.5 * (len(days) - 1), 9)) as bigint) + 2])
            then 'infinity'::double
        else days[cast(floor(round(0.5 * (len(days) - 1), 9)) as bigint) + 1]
            + (days[cast(floor(round(0.5 * (len(days) - 1), 9)) as bigint) + 2]
               - days[cast(floor(round(0.5 * (len(days) - 1), 9)) as bigint) + 1])
              * (round(0.5 * (len(days) - 1), 9) - floor(round(0.5 * (len(days) - 1), 9)))
    end), 2) end as median_days,
    case when mature then round((case
        when len(days) = 0 then null
        when round(0.9 * (len(days) - 1), 9) = floor(round(0.9 * (len(days) - 1), 9))
            then days[cast(round(0.9 * (len(days) - 1), 9) as bigint) + 1]
        when isinf(days[cast(floor(round(0.9 * (len(days) - 1), 9)) as bigint) + 2])
            then 'infinity'::double
        else days[cast(floor(round(0.9 * (len(days) - 1), 9)) as bigint) + 1]
            + (days[cast(floor(round(0.9 * (len(days) - 1), 9)) as bigint) + 2]
               - days[cast(floor(round(0.9 * (len(days) - 1), 9)) as bigint) + 1])
              * (round(0.9 * (len(days) - 1), 9) - floor(round(0.9 * (len(days) - 1), 9)))
    end), 2) end as p90_days,
    n_open_arr::bigint as open_arr,
    n_won_arr::bigint as won_arr,
    n_lost_arr::bigint as lost_arr
from joined
order by step_rank, sort_key, dimension_rank, value_rank
    );
    
  