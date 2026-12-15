-- Players' points in a match must add up to their team's score.
with players as (
    select match_id, team_id, sum(points) as points
    from {{ ref('fact_player_match') }}
    group by all
)
select p.*, t.points_for
from players as p
join {{ ref('fact_team_match') }} as t using (match_id, team_id)
where p.points <> t.points_for
