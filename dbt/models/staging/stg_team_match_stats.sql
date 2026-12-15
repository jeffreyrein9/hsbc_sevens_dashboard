-- One row per team per match, from match/{id}/stats.
-- teamStats is ordered like match.teams, so position 1 is team A.
with src as (
    select match, teamStats
    from {{ raw_json('**/matches/*.stats.json') }}
),

sides as (
    select
        match.matchId::varchar               as match_id,
        i                                    as side,
        match.teams[i].id::varchar           as team_id,
        teamStats[i].stats                   as stats
    from src, range(1, 3) as r(i)
)

select
    match_id,
    side,
    team_id,
    {{ stat('stats', 'Points') }}            as points,
    {{ stat('stats', 'Tries') }}             as tries,
    {{ stat('stats', 'Conversions') }}       as conversions,
    {{ stat('stats', 'MissedConversions') }} as missed_conversions,
    {{ stat('stats', 'PenaltyGoals') }}      as penalty_goals,
    {{ stat('stats', 'DropGoals') }}         as drop_goals,
    {{ stat('stats', 'YellowCards') }}       as yellow_cards,
    {{ stat('stats', 'RedCards') }}          as red_cards
from sides
