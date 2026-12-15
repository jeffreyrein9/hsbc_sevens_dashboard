-- Each team's record against each opponent. Feeds the opponent table on team pages.
select
    f.season,
    f.competition,
    f.gender,
    f.team_id,
    t.short_name                                as team_name,
    f.opponent_id,
    o.short_name                                as opponent_name,
    o.abbreviation                              as opponent_abbreviation,
    count(*)                                    as played,
    count(*) filter (where result = 'W')        as won,
    count(*) filter (where result = 'L')        as lost,
    count(*) filter (where result = 'D')        as drawn,
    sum(f.points_for)::integer                           as points_for,
    sum(f.points_against)::integer                       as points_against,
    sum(f.point_diff)::integer                           as point_diff,
    max(f.kickoff_utc)                          as last_met_utc
from {{ ref('fact_team_match') }} as f
join {{ ref('dim_team') }} as t on t.team_id = f.team_id
join {{ ref('dim_team') }} as o on o.team_id = f.opponent_id
group by all
