-- Cross-check against the official standings: a better finish never earns fewer series points.
select *
from (
    select
        event_id, finish_place, team_name, series_points_earned,
        lag(series_points_earned) over (partition by event_id order by finish_place) as points_one_place_higher
    from {{ ref('mart_finishes') }}
    where series_points_earned is not null
)
where series_points_earned > points_one_place_higher
