-- Anyone who scored must have been in the matchday squad, not a non-playing reserve or injured.
select *
from {{ ref('fact_player_match') }}
where (points > 0 or tries > 0 or conversions > 0) and not is_in_matchday_squad
