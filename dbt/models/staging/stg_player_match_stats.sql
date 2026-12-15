-- One row per player who registered a stat in a match. The API leaves out players with no stats.
with src as (
    select match, teamStats
    from {{ raw_json('**/matches/*.stats.json') }}
),

sides as (
    select
        match.matchId::varchar        as match_id,
        match.teams[i].id::varchar    as team_id,
        teamStats[i].playerStats      as players
    from src, range(1, 3) as r(i)
),

players as (
    select match_id, team_id, p
    from sides, unnest(sides.players) as t(p)
)

select
    match_id,
    team_id,
    p.player.altId::varchar                    as player_id,
    {{ stat('p.stats', 'Points') }}            as points,
    {{ stat('p.stats', 'Tries') }}             as tries,
    {{ stat('p.stats', 'Conversions') }}       as conversions,
    {{ stat('p.stats', 'MissedConversions') }} as missed_conversions,
    {{ stat('p.stats', 'PenaltyGoals') }}      as penalty_goals,
    {{ stat('p.stats', 'DropGoals') }}         as drop_goals,
    {{ stat('p.stats', 'YellowCards') }}       as yellow_cards,
    {{ stat('p.stats', 'RedCards') }}          as red_cards
from players
