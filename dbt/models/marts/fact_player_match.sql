-- One row per player listed for a match, with their scoring (zeros if they didn't score).
-- The list includes non-playing reserves and injured players, so use is_in_matchday_squad to count appearances.
-- The API has no minutes or ordinary substitutions, so a replacement only counts as having
-- played (confirmed_played) if the timeline shows them: a score, a card, or coming on for an HIA.
select
    sq.match_id,
    sq.player_id,
    sq.team_id,
    m.season,
    m.competition,
    m.gender,
    m.event_id,
    m.event_city,
    m.phase,
    m.kickoff_utc,
    sq.position,
    sq.shirt_number,
    sq.is_replacement,
    sq.position in ('Forward', 'Back', 'Replacement')  as is_in_matchday_squad,
    sq.position in ('Forward', 'Back')                 as is_starter,
    coalesce(ps.points, 0)              as points,
    coalesce(ps.tries, 0)               as tries,
    coalesce(ps.conversions, 0)         as conversions,
    coalesce(ps.missed_conversions, 0)  as missed_conversions,
    coalesce(ps.penalty_goals, 0)       as penalty_goals,
    coalesce(ps.drop_goals, 0)          as drop_goals,
    coalesce(ps.yellow_cards, 0)        as yellow_cards,
    coalesce(ps.red_cards, 0)           as red_cards,
    case
        when sq.position in ('Forward', 'Back') then 'Started'
        when sq.position = 'Replacement' and seen.player_id is not null then 'Came on'
        when sq.position = 'Replacement' then 'On the bench, not seen'
        else 'Not in matchday squad'
    end                                 as played_status,
    sq.position in ('Forward', 'Back') or seen.player_id is not null
                                        as confirmed_played
from {{ ref('stg_squads') }} as sq
join {{ ref('fact_match') }} as m using (match_id)
left join {{ ref('stg_player_match_stats') }} as ps
    on ps.match_id = sq.match_id and ps.player_id = sq.player_id
left join (
    select distinct match_id, player_id
    from {{ ref('stg_timeline') }}
    where player_id is not null
) as seen
    on seen.match_id = sq.match_id and seen.player_id = sq.player_id
where m.is_completed
