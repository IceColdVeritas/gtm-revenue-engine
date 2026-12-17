{# Shared calculations of the marts (tests/acceptance/CONTRACT.md, sections 8 to 10). #}

{# Business days from timestamp a to b (CONTRACT.md 10): the Monday-Friday dates after a's date up
   to and including b's date; 0 when b's date is on or before a's date. weekdays_through(d) counts
   the weekdays from Monday 1970-01-05 up to d; the delay is the difference. #}
{% macro weekdays_through(day) -%}
    (floor(datediff('day', date '1970-01-05', ({{ day }})::date) / 7) * 5
     + least(((datediff('day', date '1970-01-05', ({{ day }})::date) % 7) + 7) % 7 + 1, 5))
{%- endmacro %}

{% macro business_days(a, b) -%}
    greatest({{ weekdays_through(b) }} - {{ weekdays_through(a) }}, 0)
{%- endmacro %}

{# A percentile of a sorted list of doubles (CONTRACT.md 10): linear interpolation at position
   p * (n - 1) from 0. 'infinity' marks a missing SLA event: on a whole position the result is
   that rank's value; otherwise an infinite higher rank makes the result infinite. NULL when the
   list is empty. The position is rounded to 9 decimals so that 0.9 * 10 stays exactly 9. #}
{% macro percentile(values, p) -%}
    (case
        when len({{ values }}) = 0 then null
        when round({{ p }} * (len({{ values }}) - 1), 9) = floor(round({{ p }} * (len({{ values }}) - 1), 9))
            then {{ values }}[cast(round({{ p }} * (len({{ values }}) - 1), 9) as bigint) + 1]
        when isinf({{ values }}[cast(floor(round({{ p }} * (len({{ values }}) - 1), 9)) as bigint) + 2])
            then 'infinity'::double
        else {{ values }}[cast(floor(round({{ p }} * (len({{ values }}) - 1), 9)) as bigint) + 1]
            + ({{ values }}[cast(floor(round({{ p }} * (len({{ values }}) - 1), 9)) as bigint) + 2]
               - {{ values }}[cast(floor(round({{ p }} * (len({{ values }}) - 1), 9)) as bigint) + 1])
              * (round({{ p }} * (len({{ values }}) - 1), 9) - floor(round({{ p }} * (len({{ values }}) - 1), 9)))
    end)
{%- endmacro %}

{# A finite value rounded to `places`; an infinite one is written empty (CONTRACT.md 9). #}
{% macro finite(value, places) -%}
    (case when isinf({{ value }}) then null else round({{ value }}, {{ places }}) end)
{%- endmacro %}
