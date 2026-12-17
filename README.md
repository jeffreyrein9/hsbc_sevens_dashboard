# HSBC SVNS Dashboard

An end-to-end data project on the HSBC SVNS rugby sevens series: men's and women's, SVNS and SVNS 2.
A daily pipeline pulls match data, models it with dbt and DuckDB, and feeds a Streamlit dashboard.

**▶ Live dashboard: [hsbcsevensdashboard-xzxkw8gju6mejgnmk3ebmt.streamlit.app](https://hsbcsevensdashboard-xzxkw8gju6mejgnmk3ebmt.streamlit.app/)**

> Status: ingest, dbt models and the Streamlit dashboard are live and refresh daily.

## What the dashboard shows

- **Filters** at the top: competition (SVNS / SVNS 2 / Championship, coming in April 2027), Men's / Women's, and **Season or a single leg** (Dubai, Cape Town, ...). The leg filter changes every tab.
- **Standings:** the top 3 at the latest tournament, a medal table, the series table and **"The race so far"**, a line chart of series points after each leg with one team highlighted. For a single leg it shows that tournament's podium and final placings.
- **Point leaders:** a top-10 chart (by points, tries or conversions) and a table of every player, sortable by clicking any header.
- **Team pages:** a banner in the team's colours with its flag, plus KPI cards, the race chart with the team highlighted, its top scorers, players and record against each opponent. Picking a leg, or clicking its dot on the race chart, filters the whole page to that tournament.

## Architecture

```
svns.com JSON API ──► Python ingest ──► raw JSON ──► DuckDB + dbt ──► CSV marts ──► Streamlit
   (daily, GitHub Actions)              (data/raw)     (models)      (data/marts)
```

| Layer | Tool |
| --- | --- |
| Ingest | Python (`requests`) |
| Storage | Raw JSON files + DuckDB |
| Transform | dbt-duckdb |
| Dashboard | Streamlit (Community Cloud) |
| Orchestration | GitHub Actions, daily at 06:00 UTC |

## Data model

dbt builds everything from the raw JSON, in two layers. Staging models flatten the API responses, and the marts feed the dashboard.

| Model | Grain | Used for |
| --- | --- | --- |
| `dim_team` | team (men's and women's ids differ) | names, abbreviations |
| `dim_player` | player | name, team, position, bio |
| `fact_match` | match | results, tournament context |
| `fact_team_match` | team × match (each match twice, once from each side) | team pages |
| `fact_player_match` | player × match (whole matchday squad) | player stats |
| `mart_standings` | team × competition × season | standings, with W-L, points difference and medals |
| `mart_player_leaders` | player × competition × season | point leaders (season view) |
| `mart_head_to_head` | team × opponent | opponent summaries |
| `mart_finishes` | team × tournament (every team's finishing place) | podiums, medal table, race chart, team finishes |

There are 46 dbt tests: unique and not-null keys, plus data checks such as:
- a player's points equal 5 per try + 2 per conversion (+ 3 per penalty or drop goal)
- the stats feed's team points match the official scoreline
- players' points add up to their team's score
- every team at a finished tournament gets exactly one place, numbered 1 to n with no gaps
- finishing places agree with the official series points (a better finish never earns fewer points)
- anyone who scored was in the matchday squad

The marts are exported to sorted CSVs in `data/marts/`, and the dashboard reads those.

## Streamlit dashboard

```bash
streamlit run app/streamlit_app.py      # from the repo root, opens http://localhost:8501
```

- **Main page:** competition, Men's / Women's and Season / leg pickers, then three tabs:
  - **Standings:** "Top 3 at {latest tournament}", a medal table, the series table (series points per leg, played, won, lost, PF, PA, PD) and "The race so far". Team buttons choose which team's line is coloured.
  - **Point leaders:** a top-10 bar chart with a Points / Tries / Conversions picker. The tooltip gives tries and conversions with the points they earned, plus conversion % (N/A when a player has no attempts). Below it is a table of matches, starts, points, tries, conversions and conversion %, with search, team and minimum-points filters. Click a header to sort, and click it again to flip the order.
  - **Results:** every match of a tournament.
- **Team pages:** click a team name anywhere to open its page (links are shareable, e.g. `?team=2413`). Each page has:
  - a banner in the team's colours with its flag
  - a Season / leg picker that drives the KPI cards (series points, W-L, PF, PA, PD, podiums or finish)
  - the race chart with this team highlighted; click a dot to pick that tournament, which gets a star
  - top scorers in the team's colour, a players table, that tournament's matches, and the record against each opponent
- **What counts as a match:** the API lists each matchday squad (starters, replacements and travelling reserves) but not minutes played. "Matches" counts games where a player was named in the matchday 12.
- **Team colours** live in `data/seeds/team_styles.csv`, along with each team's country code. Flags are SVGs in `app/flags/`, from [flag-icons](https://github.com/lipis/flag-icons) (MIT licence).
- **Tables** are drawn as HTML rather than Streamlit's grid, so headers and values can be centred together.

**Deploying (free):** on [Streamlit Community Cloud](https://share.streamlit.io), choose **Create app**, pick this repo and branch `main`, and set the main file to `app/streamlit_app.py`. It redeploys on every push, including the daily data commit.

**Keeping it awake:** free Streamlit apps sleep after ~12 hours without visitors. The `Keep Streamlit app awake` workflow (`.github/workflows/keep-awake.yml`) opens the app every 6 hours in a headless browser and clicks the wake-up button if it shows.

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
python -m ingest.fetch           # pulls every event in data/seeds/events.csv, adding new ones
dbt build --project-dir dbt --profiles-dir dbt   # models + tests -> data/svns.duckdb
python -m transform.export_marts                 # marts -> data/marts/*.csv
```

Run every command from the repo root.

New tournaments are picked up automatically: each series' standings list every leg of the season, and the refresh adds a leg to `data/seeds/events.csv` once it has started. You can still add an event by hand.

## Data source

Data comes from the public JSON API behind [svns.com](https://www.svns.com) (World Rugby).
This is an unofficial, non-commercial portfolio project and isn't affiliated with World Rugby or HSBC.
