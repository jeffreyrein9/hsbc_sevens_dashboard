select
    e.event_id,
    e.season::integer                       as season,
    e.competition,
    e.gender,
    e.city,
    e.start_date::date                      as start_date,
    e.end_date::date                        as end_date,
    s.series_id,
    -- order of the tournament within its series, for "event 1, event 2..." columns
    row_number() over (
        partition by e.season, e.competition, e.gender order by e.start_date::date
    )                                       as event_number
from read_csv('{{ var("seeds_dir") }}/events.csv', header = true, all_varchar = true) as e
left join {{ ref('stg_series') }} as s
    on s.season = e.season::integer
   and s.competition = e.competition
   and s.gender = e.gender
