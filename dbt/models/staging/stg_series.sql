select
    series_id,
    season::integer as season,
    competition,
    gender
from read_csv('{{ var("seeds_dir") }}/series.csv', header = true, all_varchar = true)
