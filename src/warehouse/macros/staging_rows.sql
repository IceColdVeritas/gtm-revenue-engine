{# Where a staging model reads its rows: the engine's own raw table, or, when the variable `source` is
   `leadforge`, the adapter model of the outside dataset (docs/architecture.md, section 6, v1.1). #}
{% macro staging_rows(entity) -%}
    {%- if var('source', 'generator') == 'leadforge' -%}{{ ref('leadforge_' ~ entity) }}
    {%- else -%}{{ source('raw', entity) }}{%- endif -%}
{%- endmacro %}
