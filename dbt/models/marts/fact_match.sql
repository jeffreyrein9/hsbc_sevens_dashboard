-- One row per match, with tournament context.
select
    m.match_id,
    m.event_id,
    e.season,
    e.competition,
    e.gender,
    e.city          as event_city,
    e.event_number,
    m.match_number,
    m.phase,
    m.phase_type,
    m.kickoff_utc,
    m.match_date,
    m.venue,
    m.team_a_id,
    m.team_b_id,
    m.score_a,
    m.score_b,
    case
        when not m.is_completed then null
        when m.score_a > m.score_b then m.team_a_id
        when m.score_b > m.score_a then m.team_b_id
    end             as winner_team_id,
    m.status,
    m.is_completed
from {{ ref('stg_matches') }} as m
join {{ ref('stg_events') }} as e using (event_id)
