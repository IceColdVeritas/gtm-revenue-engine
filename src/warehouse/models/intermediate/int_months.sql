-- The cohort months (CONTRACT.md 9): every month from start_date's month to the month of
-- as_of - 1 day; month M is mature when the first day of M+1 plus cohort_window_days is on or
-- before as_of.
select
    strftime(month_start, '%Y-%m') as cohort_month,
    month_start::date as month_start,
    (month_start + interval 1 month)::date as next_month_start,
    (month_start + interval 1 month + interval {{ var('cohort_window_days') }} day) <= timestamp '{{ var('as_of') }}' as mature
from (
    select unnest(generate_series(
        date_trunc('month', date '{{ var('start_date') }}'),
        date_trunc('month', date '{{ var('as_of') }}' - interval 1 day),
        interval 1 month)) as month_start
)
