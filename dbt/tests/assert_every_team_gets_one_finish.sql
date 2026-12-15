-- Once a tournament's Cup Final is played, every team that played there has exactly
-- one finishing place, and the places run 1, 2, 3 ... n with no gaps or repeats.
with finished as (
    select event_id from {{ ref('fact_match') }}
    where phase = 'Cup Final' and is_completed
),

teams as (
    select distinct event_id, team_id from {{ ref('fact_team_match') }}
    where event_id in (select event_id from finished)
),

checks as (
    select
        t.event_id,
        count(distinct t.team_id)           as teams,
        count(f.finish_place)               as finishes,
        count(distinct f.finish_place)      as distinct_places,
        max(f.finish_place)                 as max_place
    from teams as t
    left join {{ ref('mart_finishes') }} as f
        on f.event_id = t.event_id and f.team_id = t.team_id
    group by t.event_id
)

select * from checks
where finishes <> teams or distinct_places <> teams or max_place <> teams
