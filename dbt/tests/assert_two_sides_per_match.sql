-- Every completed match appears exactly twice in fact_team_match.
select m.match_id, count(t.team_id) as sides
from {{ ref('fact_match') }} as m
left join {{ ref('fact_team_match') }} as t using (match_id)
where m.is_completed
group by m.match_id
having count(t.team_id) <> 2
