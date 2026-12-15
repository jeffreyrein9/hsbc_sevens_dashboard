"""Export the dbt marts from DuckDB to sorted CSV files in data/marts/.

The dashboards read these CSVs (Streamlit directly, Tableau through Google Sheets).
CSV rather than the .duckdb file, because a DuckDB file's bytes change on every
build even when the data doesn't. Sorted CSVs are byte-identical when the data is
the same, which keeps the daily commit idempotent and the diffs readable.

Usage (from the repo root, after `dbt build`):
    python -m transform.export_marts
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "svns.duckdb"
OUT_DIR = ROOT / "data" / "marts"

# table -> columns that uniquely order its rows
TABLES = {
    "dim_team": ["team_id"],
    "dim_player": ["player_id"],
    "fact_match": ["match_id"],
    "fact_team_match": ["match_id", "team_id"],
    "fact_player_match": ["match_id", "player_id"],
    "mart_standings": ["season", "competition", "gender", "team_id"],
    "mart_player_leaders": ["season", "competition", "gender", "player_id", "team_id"],
    "mart_head_to_head": ["season", "competition", "gender", "team_id", "opponent_id"],
    "mart_finishes": ["event_id", "finish_place"],
}


def export(db_path: Path = DB_PATH, out_dir: Path = OUT_DIR) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path), read_only=True)
    con.execute("set timezone = 'UTC'")  # same timestamps on any machine
    written = []
    for table, keys in TABLES.items():
        cols = [r[0] for r in con.execute(f"describe marts.{table}").fetchall()]
        # Lists (e.g. event_points) become "18|20|0" so they survive CSV and Sheets.
        select = ", ".join(
            f"array_to_string({c}, '|') as {c}" if c == "event_points" else c for c in cols
        )
        path = out_dir / f"{table}.csv"
        tmp = path.with_suffix(".csv.tmp")
        con.execute(
            f"copy (select {select} from marts.{table} order by {', '.join(keys)}) "
            f"to '{tmp.as_posix()}' (header, delimiter ',')"
        )
        new = tmp.read_bytes()
        if path.exists() and path.read_bytes() == new:
            tmp.unlink()
        else:
            tmp.replace(path)
            written.append(path)
    con.close()
    return written


if __name__ == "__main__":
    changed = export()
    print(f"exported {len(TABLES)} tables, {len(changed)} changed")
    sys.exit(0)
