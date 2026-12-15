-- The stats feed and the scoreline must agree for every team in every match.
select t.match_id, t.team_id, t.points, m.score_a, m.score_b
from {{ ref('stg_team_match_stats') }} as t
join {{ ref('fact_match') }} as m using (match_id)
where t.points <> case t.side when 1 then m.score_a else m.score_b end
