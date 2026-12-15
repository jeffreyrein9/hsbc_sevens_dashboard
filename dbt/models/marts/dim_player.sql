-- One row per player, with the team and position from their most recent match.
select
    s.player_id,
    s.player_name,
    s.team_id,
    t.short_name    as team_name,
    t.gender,
    s.position,
    s.country,
    s.birth_date,
    s.height_cm,
    s.weight_kg
from {{ ref('stg_squads') }} as s
join {{ ref('fact_match') }} as m using (match_id)
join {{ ref('dim_team') }} as t on t.team_id = s.team_id
qualify row_number() over (partition by s.player_id order by m.kickoff_utc desc) = 1
