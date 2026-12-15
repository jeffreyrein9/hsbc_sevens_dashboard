-- A player's points must equal 5 per try, 2 per conversion, 3 per penalty or drop goal.
select *
from {{ ref('fact_player_match') }}
where points <> 5 * tries + 2 * conversions + 3 * penalty_goals + 3 * drop_goals
