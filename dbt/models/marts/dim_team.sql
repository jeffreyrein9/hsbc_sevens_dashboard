-- Every team seen in a schedule or a standings table. Ids differ for men and women.
with from_standings as (
    select distinct
        st.team_id,
        st.team_name,
        trim(regexp_replace(st.team_name, '\s*7s$', '')) as short_name,
        st.abbreviation,
        se.gender
    from {{ ref('stg_standings') }} as st
    join {{ ref('stg_series') }} as se using (series_id)
),

all_teams as (
    select * from {{ ref('stg_teams') }}
    union
    select * from from_standings
)

select * from all_teams
qualify row_number() over (partition by team_id order by team_name) = 1
