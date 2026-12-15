-- Match events from match/{id}/timeline: tries, conversions, cards and HIA substitutions.
-- The API does not log ordinary substitutions, only those for head injury assessments (HIA).
with src as (
    select match, timeline
    from {{ raw_json('**/matches/*.timeline.json') }}
)

select
    match.matchId::varchar                           as match_id,
    match.teams[e.teamIndex + 1].id::varchar         as team_id,
    e.playerAltId::varchar                           as player_id,
    e.phase                                          as period,
    e.time.secs                                      as match_second,
    e.type                                           as event_type,
    e.typeLabel                                      as event_label,
    e."group"                                        as event_group,
    e.points                                         as points
from src, unnest(src.timeline) as t(e)
