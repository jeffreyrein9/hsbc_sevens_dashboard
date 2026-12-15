-- One row per player: team from their most recent match, and their usual starting position
-- (Forward or Back; 'Replacement' if they have only come off the bench).
select
    s.player_id,
    s.player_name,
    s.team_id,
    t.short_name    as team_name,
    t.gender,
    coalesce(pos.usual_position, 'Replacement') as position,
    s.country,
    s.birth_date,
    s.height_cm,
    s.weight_kg
from {{ ref('stg_squads') }} as s
join {{ ref('fact_match') }} as m using (match_id)
join {{ ref('dim_team') }} as t on t.team_id = s.team_id
left join (
    select player_id, mode(position) as usual_position
    from {{ ref('stg_squads') }}
    where position in ('Forward', 'Back')
    group by player_id
) as pos on pos.player_id = s.player_id
qualify row_number() over (partition by s.player_id order by m.kickoff_utc desc) = 1
