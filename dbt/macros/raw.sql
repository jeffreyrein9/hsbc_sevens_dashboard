{# Read every raw JSON file matching a pattern, tolerant of fields that come and go. #}
{% macro raw_json(pattern) -%}
    read_json_auto('{{ var("raw_dir") }}/{{ pattern }}', filename = true, union_by_name = true)
{%- endmacro %}

{# A numeric stat from a stats struct; 0 when the API leaves it out (it omits zeros). #}
{% macro stat(struct_expr, key) -%}
    coalesce(cast(json_extract_string(to_json({{ struct_expr }}), '$.{{ key }}') as double), 0)::integer
{%- endmacro %}
