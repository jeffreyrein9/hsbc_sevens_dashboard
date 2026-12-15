-- Every team's finishing place at every tournament.
-- Places come from the placing matches: the Cup Final decides 1st and 2nd, and
-- an "Nth Place Play-Off" gives N to the winner and N+1 to the loser.
-- This works for any tournament size (3rd, 5th, 7th, 9th... play-offs).
with deciders as (
    select
        *,
        case
            when phase = 'Cup Final' then 1
            else try_cast(regexp_extract(phase, '^(\d+)(st|nd|rd|th) Place Play-Off$', 1) as integer)
        end as top_place
    from {{ ref('fact_match') }}
    where is_completed
),

finishes as (
    select event_id, match_id, top_place as finish_place, winner_team_id as team_id
    from deciders where top_place is not null
    union all
    select event_id, match_id, top_place + 1,
           case when winner_team_id = team_a_id then team_b_id else team_a_id end
    from deciders where top_place is not null
),

series_points as (
    -- Series points each team earned at each event, from the official standings.
    select se.season, se.competition, se.gender, st.team_id, i as event_number, st.event_points[i] as points
    from {{ ref('stg_standings') }} as st
    join {{ ref('stg_series') }} as se using (series_id),
         range(1, len(st.event_points) + 1) as r(i)
)

select
    f.event_id,
    m.season,
    m.competition,
    m.gender,
    m.event_city,
    m.event_number,
    f.finish_place,
    f.finish_place <= 3                         as is_podium,
    f.team_id,
    t.short_name                                as team_name,
    t.abbreviation,
    sp.points                                   as series_points_earned,
    m.phase                                     as decided_in,
    m.score_a || '-' || m.score_b               as decider_score,
    f.match_id                                  as decider_match_id
from finishes as f
join {{ ref('fact_match') }} as m on m.match_id = f.match_id
join {{ ref('dim_team') }} as t on t.team_id = f.team_id
left join series_points as sp
    on sp.season = m.season and sp.competition = m.competition and sp.gender = m.gender
   and sp.team_id = f.team_id and sp.event_number = m.event_number
