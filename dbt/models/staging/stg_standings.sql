-- Official series standings as published by the API.
with src as (
    select id::varchar as series_id, entries
    from {{ raw_json('**/standings.json') }}
)

select
    s.series_id,
    e.team.id::varchar                       as team_id,
    e.team.name                              as team_name,
    e.team.abbreviation                      as abbreviation,
    nullif(e.position::integer, 0)           as series_position,
    e.totalPoints::integer                   as series_points,
    e.eventPoints::integer[] as event_points
from src as s, unnest(s.entries) as t(e)
