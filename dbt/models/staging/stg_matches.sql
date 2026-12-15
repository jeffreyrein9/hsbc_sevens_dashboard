with schedules as (
    select event.id::varchar as event_id, matches
    from {{ raw_json('**/schedule.json') }}
),

matches as (
    select s.event_id, m
    from schedules as s, unnest(s.matches) as t(m)
)

select
    m.matchId::varchar                                  as match_id,
    event_id,
    m.description                                       as match_label,
    try_cast(regexp_extract(m.description, '(\d+)', 1) as integer) as match_number,
    m.eventPhase                                        as phase,
    m.eventPhaseId.type                                 as phase_type,
    to_timestamp(m.time.millis / 1000)                  as kickoff_utc,
    m.time.label::date                                  as match_date,
    m.venue.name                                        as venue,
    m.venue.city                                        as city,
    m.teams[1].id::varchar                              as team_a_id,
    m.teams[2].id::varchar                              as team_b_id,
    m.scores[1]::integer                                as score_a,
    m.scores[2]::integer                                as score_b,
    m.status                                            as status,
    m.status = 'C'                                      as is_completed
from matches
