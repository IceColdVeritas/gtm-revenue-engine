-- Every month: start + new + expansion - contraction - churn = end, and each start is the previous
-- end (CONTRACT.md 9). A returned row fails the build.
select month
from (
    select *, lag(end_arr, 1, 0) over (order by month) as previous_end
    from "warehouse"."marts"."arr_bridge"
)
where end_arr <> start_arr + new_arr + expansion_arr - contraction_arr - churn_arr
   or start_arr <> previous_end