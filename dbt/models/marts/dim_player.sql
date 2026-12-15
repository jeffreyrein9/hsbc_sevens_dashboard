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
    -- Most frequent starting position. Ties go to the more recent one, then alphabetically,
    -- so the result is the same on every run (mode() picks arbitrarily on a tie).
    select player_id, position as usual_position
    from (
        select sq.player_id, sq.position, count(*) as n, max(fm.kickoff_utc) as last_used
        from {{ ref('stg_squads') }} as sq
        join {{ ref('fact_match') }} as fm using (match_id)
        where sq.position in ('Forward', 'Back')
        group by all
    )
    qualify row_number() over (
        partition by player_id order by n desc, last_used desc, position
    ) = 1
) as pos on pos.player_id = s.player_id
qualify row_number() over (partition by s.player_id order by m.kickoff_utc desc) = 1
