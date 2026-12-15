# HSBC SVNS Sevens Dashboard

An end-to-end data project on the HSBC SVNS rugby sevens series: men's and women's, SVNS and SVNS 2.
A daily pipeline pulls match data, models it with dbt and DuckDB, and feeds two dashboards: Streamlit and Tableau Public.

> Status: **Phase 2 of 6, ingest.** The dashboards come in later phases.

## What the dashboards show

- **Standings**, with a podium strip (1st, 2nd and 3rd at every tournament) and a medal table
- **Point leaders**: points, tries and conversions per player, sortable by any column
- **Team pages**: players, record, and an opponent summary (W-L, points for, against, differential)
- **Filters**: competition (SVNS / SVNS 2 / Championship, which is coming in April 2027) and Men's / Women's

## Architecture

```
svns.com JSON API ──► Python ingest ──► raw JSON ──► DuckDB + dbt ──► Streamlit
   (daily, GitHub Actions)              (data/raw)     (marts)     └─► Google Sheets ──► Tableau Public
```

| Layer | Tool |
| --- | --- |
| Ingest | Python (`requests`) |
| Storage | Raw JSON files + DuckDB |
| Transform | dbt-duckdb |
| Dashboards | Streamlit, Tableau Public (through Google Sheets) |
| Orchestration | GitHub Actions, daily at 06:00 UTC |

## Idempotent by design

Running the pipeline twice changes nothing the second time, and CI checks for this on every run.

- Every item has one fixed path: `data/raw/{season}/{competition}/{gender}/{event_id}/...`
- Writes go to a temp file and are then renamed, so a failed run never leaves half a file
- A file is only rewritten when its content hash changes
- Finished matches are fetched once and then skipped
- Fields that change on every request (match clock, player age) are stripped before saving
- `data/ingest_log.csv` is upserted by key, never appended to

## Run it locally

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest tests -q        # unit tests, no network
python -m ingest.fetch           # pulls every event listed in data/seeds/events.csv
```

When a new tournament is published, add its event IDs to `data/seeds/events.csv`.

## Data source

Data comes from the public JSON API behind [svns.com](https://www.svns.com) (World Rugby).
This is an unofficial, non-commercial portfolio project and isn't affiliated with World Rugby or HSBC.
