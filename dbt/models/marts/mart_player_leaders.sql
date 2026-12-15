-- Season totals per player per competition. Feeds the sortable point-leaders table.
select
    f.season,
    f.competition,
    f.gender,
    f.player_id,
    p.player_name,
    f.team_id,
    t.short_name                                    as team_name,
    t.abbreviation,
    p.position,
    count(*) filter (where f.is_in_matchday_squad)  as matches,
    count(*) filter (where f.squad_role = 'Starter')             as starts,
    count(*) filter (where f.squad_role = 'Replacement')         as replacement_apps,
    count(*) filter (where f.squad_role = 'Non-Playing Reserve') as non_playing_reserve,
    sum(f.points)::integer                                   as points,
    sum(f.tries)::integer                                    as tries,
    sum(f.conversions)::integer                              as conversions,
    sum(f.missed_conversions)::integer                       as missed_conversions,
    round(sum(f.conversions) / nullif(sum(f.conversions) + sum(f.missed_conversions), 0), 3)
                                                    as conversion_rate,
    sum(f.yellow_cards)::integer                             as yellow_cards,
    sum(f.red_cards)::integer                                as red_cards
from {{ ref('fact_player_match') }} as f
join {{ ref('dim_player') }} as p using (player_id)
join {{ ref('dim_team') }} as t on t.team_id = f.team_id
group by all
having count(*) filter (where f.is_in_matchday_squad) > 0
