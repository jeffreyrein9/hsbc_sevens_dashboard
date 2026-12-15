-- Each completed match twice, once from each side. This makes team and opponent summaries a group-by.
with sides as (
    select match_id, 1 as side, team_a_id as team_id, team_b_id as opponent_id,
           score_a as points_for, score_b as points_against
    from {{ ref('fact_match') }} where is_completed
    union all
    select match_id, 2, team_b_id, team_a_id, score_b, score_a
    from {{ ref('fact_match') }} where is_completed
)

select
    s.match_id,
    m.event_id,
    m.season,
    m.competition,
    m.gender,
    m.event_city,
    m.event_number,
    m.phase,
    m.kickoff_utc,
    s.team_id,
    s.opponent_id,
    s.points_for,
    s.points_against,
    s.points_for - s.points_against        as point_diff,
    case
        when s.points_for > s.points_against then 'W'
        when s.points_for < s.points_against then 'L'
        else 'D'
    end                                     as result,
    coalesce(ts.tries, 0)                   as tries_for,
    coalesce(os.tries, 0)                   as tries_against,
    coalesce(ts.conversions, 0)             as conversions_for,
    coalesce(ts.yellow_cards, 0)            as yellow_cards,
    coalesce(ts.red_cards, 0)               as red_cards
from sides as s
join {{ ref('fact_match') }} as m using (match_id)
left join {{ ref('stg_team_match_stats') }} as ts
    on ts.match_id = s.match_id and ts.team_id = s.team_id
left join {{ ref('stg_team_match_stats') }} as os
    on os.match_id = s.match_id and os.team_id = s.opponent_id
