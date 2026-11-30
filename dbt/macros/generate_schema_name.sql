{#- Par défaut dbt crée "<schéma cible>_<schéma>" (ex. marts_snapshots).
    On veut EXACTEMENT les schémas du contrat : snapshots, marts.
    Sinon les droits d'analyst et la sauvegarde partielle visent des schémas inexistants. -#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}