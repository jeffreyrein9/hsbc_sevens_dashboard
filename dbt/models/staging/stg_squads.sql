-- Matchday squads from match/{id}/summary: everyone named for the match, scorers or not.
with src as (
    select match, teams
    from {{ raw_json('**/matches/*.summary.json') }}
),

sides as (
    select
        match.matchId::varchar        as match_id,
        match.teams[i].id::varchar    as team_id,
        teams[i].teamList.list        as squad
    from src, range(1, 3) as r(i)
)

select
    match_id,
    team_id,
    s.player.altId::varchar                 as player_id,
    s.player.name.display                   as player_name,
    s.player.country                        as country,
    s.player.dob.label::date                as birth_date,
    s.player.height                         as height_cm,
    s.player.weight                         as weight_kg,
    s.positionLabel                         as position,
    try_cast(s.number as integer)           as shirt_number,
    coalesce(s.player.isReplacement, false) as is_replacement
from sides, unnest(sides.squad) as t(s)
