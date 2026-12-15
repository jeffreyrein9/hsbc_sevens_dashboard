-- Top 3 at each tournament: Cup Final winner and loser, then the 3rd Place Play-Off winner.
with deciders as (
    select *
    from {{ ref('fct_match') }}
    where is_completed
      and phase in ('Cup Final', '3rd Place Play-Off')
),

finishes as (
    select event_id, 1 as finish_place, winner_team_id as team_id, match_id from deciders where phase = 'Cup Final'
    union all
    select event_id, 2, case when winner_team_id = team_a_id then team_b_id else team_a_id end, match_id
    from deciders where phase = 'Cup Final'
    union all
    select event_id, 3, winner_team_id, match_id from deciders where phase = '3rd Place Play-Off'
)

select
    p.event_id,
    m.season,
    m.competition,
    m.gender,
    m.event_city,
    m.event_number,
    p.finish_place,
    p.team_id,
    t.short_name                                         as team_name,
    t.abbreviation,
    m.score_a || '-' || m.score_b                        as decider_score,
    p.match_id                                           as decider_match_id
from finishes as p
join {{ ref('fct_match') }} as m using (match_id)
join {{ ref('dim_team') }} as t on t.team_id = p.team_id
