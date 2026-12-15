-- Once a tournament's Cup Final is played, it has exactly 3 podium places.
select f.event_id, count(p.finish_place) as places
from {{ ref('fct_match') }} as f
left join {{ ref('mart_podiums') }} as p using (event_id)
where f.phase = 'Cup Final' and f.is_completed
group by f.event_id
having count(p.finish_place) <> 3
