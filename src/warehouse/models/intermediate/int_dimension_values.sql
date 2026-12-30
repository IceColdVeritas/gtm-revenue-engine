-- Every dimension value of the marts (CONTRACT.md 4 and 9): all, segment, channel, region and the
-- nine segment|region pairs. A channel outside the engine's own list (outside data, v1.1) follows them. Every step and cohort gets a row for each, also with no entities.
with segments as (select * from (values ('smb', 1), ('mid_market', 2), ('enterprise', 3)) as t(value, rank)),
regions as (select * from (values ('na', 1), ('emea', 2), ('apac', 3)) as t(value, rank)),
known_channels as (
    select * from (values ('organic_search', 1), ('paid_search', 2), ('paid_social', 3), ('referral', 4),
                          ('events', 5), ('outbound', 6), ('product', 7)) as t(value, rank)
),
channels as (
    select value, rank from known_channels
    union all
    select distinct channel, 8 from {{ ref('stg_contacts') }}
    where channel not in (select value from known_channels)
)
select 'all' as dimension, 'all' as dimension_value, 0 as dimension_rank, 0 as value_rank
union all select 'segment', value, 1, rank from segments
union all select 'channel', value, 2, rank from channels
union all select 'region', value, 3, rank from regions
union all
select 'segment_region', s.value || '|' || r.value, 4, s.rank * 10 + r.rank
from segments as s cross join regions as r
