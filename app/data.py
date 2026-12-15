"""Load the exported dbt marts (data/marts/*.csv) for the dashboard."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
MARTS = ROOT / "data" / "marts"
SEEDS = ROOT / "data" / "seeds"

COMPETITIONS = ["SVNS", "SVNS 2", "Championship"]
GENDERS = {"Men's": "men", "Women's": "women"}
CHAMPIONSHIP_DATE = "April 2027"
FLAG_URL = "https://flagcdn.com/w640/{code}.png"


def _read(name: str, **kwargs) -> pd.DataFrame:
    path = MARTS / f"{name}.csv"
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, **kwargs)


@st.cache_data(ttl=3600)
def load() -> dict[str, pd.DataFrame]:
    ids = {"team_id": str, "opponent_id": str, "team_a_id": str, "team_b_id": str,
           "winner_team_id": str, "player_id": str, "match_id": str, "event_id": str}
    d = {name: _read(name, dtype=ids) for name in (
        "dim_team", "dim_player", "fact_match", "fact_team_match", "fact_player_match",
        "mart_standings", "mart_player_leaders", "mart_head_to_head", "mart_finishes",
    )}
    styles = pd.read_csv(SEEDS / "team_styles.csv")
    d["dim_team"] = d["dim_team"].merge(styles, on="abbreviation", how="left")
    d["events"] = pd.read_csv(SEEDS / "events.csv", dtype={"event_id": str})
    return d


def team_style(team: pd.Series) -> tuple[str, str, str | None]:
    """Primary colour, secondary colour and flag URL for a team row."""
    primary = team.get("primary_color") if isinstance(team.get("primary_color"), str) else "#1F2937"
    secondary = team.get("secondary_color") if isinstance(team.get("secondary_color"), str) else "#6B7280"
    code = team.get("country_code")
    flag = FLAG_URL.format(code=code) if isinstance(code, str) else None
    return primary, secondary, flag
