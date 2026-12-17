
    

    create  table
      "warehouse"."marts"."renewal_timing__dbt_tmp"
  
    
    as (
      -- renewal_timing.csv (CONTRACT.md 9): per Renewal due cohort and dimension value, how many days
-- before the term end each renewal opportunity was opened (term_end - created_at date).
with grid as (
    select c.cohort, c.mature, c.sort_key, d.dimension, d.dimension_value, d.dimension_rank, d.value_rank
    from "warehouse"."staging"."int_cohorts" as c
    cross join "warehouse"."staging"."int_dimension_values" as d
),
due as (
    select *, datediff('day', renewal_created_at::date, term_end)::double as days_before_end
    from "warehouse"."staging"."int_entry_groups"
    where step = 'C7'
),
groups as (
    select
        cohort, dimension, dimension_value,
        count(*) as renewals_due,
        count(days_before_end) as opened,
        count_if(days_before_end >= 90) as opened_90,
        count_if(days_before_end >= 60) as opened_60,
        count_if(days_before_end >= 30) as opened_30,
        list_sort(list(days_before_end) filter (where days_before_end is not null)) as days
    from due
    group by cohort, dimension, dimension_value
),
joined as (
    select
        g.*,
        coalesce(x.renewals_due, 0) as n_due,
        coalesce(x.opened, 0) as n_opened,
        coalesce(x.opened_90, 0) as n_90,
        coalesce(x.opened_60, 0) as n_60,
        coalesce(x.opened_30, 0) as n_30,
        coalesce(x.days, []::double[]) as days
    from grid as g
    left join groups as x
        on g.cohort = x.cohort and g.dimension = x.dimension and g.dimension_value = x.dimension_value
)
select
    cohort as cohort_month,
    dimension,
    dimension_value,
    mature::integer as mature,
    n_due::bigint as renewals_due,
    case when mature then n_opened::bigint end as opened,
    case when mature then n_90::bigint end as opened_90,
    case when mature then n_60::bigint end as opened_60,
    case when mature then n_30::bigint end as opened_30,
    case when mature and n_due > 0 then round(n_90 / n_due, 4) end as share_90,
    case when mature and n_due > 0 then round(n_60 / n_due, 4) end as share_60,
    case when mature and n_due > 0 then round(n_30 / n_due, 4) end as share_30,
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
    end), 2) end as median_days_before_end
from joined
order by sort_key, dimension_rank, value_rank
    );
    
  