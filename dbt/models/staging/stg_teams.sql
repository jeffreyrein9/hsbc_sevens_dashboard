-- Teams as they appear in match schedules. Team ids are separate for men and women.
with sides as (
    select m.teams as teams, event.id::varchar as event_id
    from {{ raw_json('**/schedule.json') }}, unnest(matches) as t(m)
),

teams as (
    select distinct
        t.id::varchar     as team_id,
        t.name            as team_name,
        t.abbreviation    as abbreviation,
        e.gender
    from sides, unnest(sides.teams) as u(t)
    join {{ ref('stg_events') }} as e on e.event_id = sides.event_id
)

select
    team_id,
    team_name,
    trim(regexp_replace(team_name, '\s*7s$', ''))   as short_name,
    abbreviation,
    gender
from teams
