-- Series table: official series points plus record, points difference and podium counts.
with record as (
    select
        season, competition, gender, team_id,
        count(*)                                    as played,
        count(*) filter (where result = 'W')        as won,
        count(*) filter (where result = 'L')        as lost,
        count(*) filter (where result = 'D')        as drawn,
        sum(points_for)::integer                             as points_for,
        sum(points_against)::integer                         as points_against,
        sum(point_diff)::integer                             as point_diff,
        sum(tries_for)::integer                              as tries_for
    from {{ ref('fact_team_match') }}
    group by all
),

medals as (
    select
        season, competition, gender, team_id,
        count(*) filter (where finish_place = 1) as golds,
        count(*) filter (where finish_place = 2) as silvers,
        count(*) filter (where finish_place = 3) as bronzes
    from {{ ref('mart_finishes') }}
    group by all
),

official as (
    select se.season, se.competition, se.gender, st.*
    from {{ ref('stg_standings') }} as st
    join {{ ref('stg_series') }} as se using (series_id)
)

select
    o.season,
    o.competition,
    o.gender,
    o.series_position,
    o.team_id,
    t.short_name                    as team_name,
    t.abbreviation,
    o.series_points,
    o.event_points,
    coalesce(r.played, 0)           as played,
    coalesce(r.won, 0)              as won,
    coalesce(r.lost, 0)             as lost,
    coalesce(r.drawn, 0)            as drawn,
    coalesce(r.points_for, 0)       as points_for,
    coalesce(r.points_against, 0)   as points_against,
    coalesce(r.point_diff, 0)       as point_diff,
    coalesce(r.tries_for, 0)        as tries_for,
    coalesce(m.golds, 0)            as golds,
    coalesce(m.silvers, 0)          as silvers,
    coalesce(m.bronzes, 0)          as bronzes
from official as o
join {{ ref('dim_team') }} as t on t.team_id = o.team_id
left join record as r
    on r.season = o.season and r.competition = o.competition and r.gender = o.gender and r.team_id = o.team_id
left join medals as m
    on m.season = o.season and m.competition = o.competition and m.gender = o.gender and m.team_id = o.team_id
