# HSBC SVNS Sevens Dashboard

An end-to-end data project on the HSBC SVNS rugby sevens series: men's and women's, SVNS and SVNS 2.
A daily pipeline pulls match data, models it with dbt and DuckDB, and feeds two dashboards: Streamlit and Tableau Public.

> Status: **Phase 4 of 6, Streamlit dashboard.** Ingest, dbt models and the Streamlit app are done. Tableau Public is next.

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

## Data model

dbt builds everything from the raw JSON, in two layers. Staging models flatten the API responses, and the marts feed the dashboards.

| Model | Grain | Used for |
| --- | --- | --- |
| `dim_team` | team (men's and women's ids differ) | names, abbreviations |
| `dim_player` | player | name, team, position, bio |
| `fact_match` | match | results, tournament context |
| `fact_team_match` | team × match (each match twice, once from each side) | team pages |
| `fact_player_match` | player × match (everyone listed) | player stats, played status |
| `mart_standings` | team × competition × season | standings, with W-L, points difference and medals |
| `mart_player_leaders` | player × competition × season | sortable point leaders |
| `mart_head_to_head` | team × opponent | opponent summaries |
| `mart_finishes` | team × tournament (every team's finishing place) | podium strip, medal table, team finishing history |

There are 47 dbt tests: unique and not-null keys, plus data checks such as:
- a player's points equal 5 per try + 2 per conversion (+ 3 per penalty or drop goal)
- the stats feed's team points match the official scoreline
- players' points add up to their team's score
- every team at a finished tournament gets exactly one place, numbered 1 to n with no gaps
- finishing places agree with the official series points (a better finish never earns fewer points)
- anyone who scored was in the matchday squad

**Known data gap:** the API has no minutes played and doesn't log ordinary substitutions, only head-injury (HIA) replacements. So `played_status` marks a replacement as "Came on" only when the timeline proves it (a score, a card or an HIA sub). Otherwise it's "On the bench, not seen".

The marts are exported to sorted CSVs in `data/marts/`, and the dashboards read those.

## Streamlit dashboard

```bash
streamlit run app/streamlit_app.py      # from the repo root, opens http://localhost:8501
```

- **Main page:** Competition (SVNS / SVNS 2 / Championship) and Men's / Women's filters, then three tabs:
  - **Standings:** top 3 at each tournament, a medal table, and the series table with points per tournament, W-L and points difference
  - **Point leaders:** every player's matches, starts, points, tries, conversions and conversion %, sortable by any column, with search, team and minimum-points filters
  - **Results:** every match of a chosen tournament
- **Team pages:** click a team, or a player's row, to open the team's page. It has a banner in the team's colours with its logo (from `app/logos/`, or a badge with the abbreviation until one is added), and shows key numbers, finishing places, players, record against each opponent and results. Links are shareable, e.g. `?team=2413`.
- Team colours live in `data/seeds/team_styles.csv`. To add logos, see `app/logos/README.md`.

**Deploying (free):** on [Streamlit Community Cloud](https://share.streamlit.io), choose **Create app**, pick this repo and branch `main`, and set the main file to `app/streamlit_app.py`. It redeploys on every push, including the daily data commit.

## Browse and query the tables

### On GitHub, with no setup

The final tables are committed as CSVs in [`data/marts/`](data/marts), refreshed every day. Click any file and GitHub shows it as a searchable table. On a pull request, go to **Files changed**, then open a CSV's **⋯** menu and pick **View file**.

### Locally, with SQL

1. Clone the repo, for example with GitHub Desktop: **File > Clone repository**.
2. Open a terminal in the repo folder, then set up Python and build the database:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate          # Windows (macOS/Linux: source .venv/bin/activate)
   pip install -r requirements.txt
   dbt build --project-dir dbt --profiles-dir dbt
   ```
   This creates `data/svns.duckdb`, which isn't committed, from the raw JSON in `data/raw/`. It runs all the tests too.
3. Install the DuckDB command-line tool (v1.2.1 or newer):
   - Windows: `winget install DuckDB.cli`
   - macOS: `brew install duckdb`
4. Open the database in DuckDB's local UI, a SQL notebook in your browser:
   ```bash
   duckdb data/svns.duckdb -ui
   ```
   It opens at `http://localhost:4213`. The tables are in the `marts` and `staging` schemas, for example:
   ```sql
   select * from marts.mart_standings where competition = 'SVNS' order by gender, series_position;
   ```
5. Close the UI (Ctrl+C in the terminal) before running `dbt build` again, since DuckDB lets only one program write to the file at a time.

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
dbt build --project-dir dbt --profiles-dir dbt   # models + tests -> data/svns.duckdb
python -m transform.export_marts                 # marts -> data/marts/*.csv
```

Run every command from the repo root.

When a new tournament is published, add its event IDs to `data/seeds/events.csv`.

## Data source

Data comes from the public JSON API behind [svns.com](https://www.svns.com) (World Rugby).
This is an unofficial, non-commercial portfolio project and isn't affiliated with World Rugby or HSBC.
