"""Load the exported dbt marts (data/marts/*.csv) for the dashboard."""

from __future__ import annotations

import base64
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
MARTS = ROOT / "data" / "marts"
SEEDS = ROOT / "data" / "seeds"

COMPETITIONS = ["SVNS", "SVNS 2", "Championship"]
GENDERS = {"Men's": "men", "Women's": "women"}
CHAMPIONSHIP_DATE = "April 2027"
LOGOS = Path(__file__).resolve().parent / "logos"  # unused for now: logos are shelved, flags are shown
FLAGS = Path(__file__).resolve().parent / "flags"  # SVGs from lipis/flag-icons (MIT)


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
    log = ROOT / "data" / "ingest_log.csv"
    d["ingest_log"] = pd.read_csv(log, usecols=["changed_at"]) if log.exists() else pd.DataFrame()
    return d


def team_style(team: pd.Series) -> tuple[str, str, str]:
    """Primary colour, secondary colour, and the team's flag (or an abbreviation badge) as HTML."""
    primary = team.get("primary_color") if isinstance(team.get("primary_color"), str) else "#1F2937"
    secondary = team.get("secondary_color") if isinstance(team.get("secondary_color"), str) else "#6B7280"
    code = team.get("country_code") if isinstance(team.get("country_code"), str) else ""
    return primary, secondary, flag_html(code, str(team.get("abbreviation", "")), str(team.get("short_name", "")))


def flag_html(country_code: str, abbreviation: str, name: str) -> str:
    """The country's flag from app/flags/, otherwise a badge with the team's abbreviation."""
    path = FLAGS / f"{country_code}.svg"
    if country_code and path.exists():
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        return f"<img class='team-flag' src='data:image/svg+xml;base64,{data}' alt='{name} flag'>"
    return f"<div class='team-badge' aria-label='{name}'>{abbreviation}</div>"


def logo_data_uri(abbreviation: str) -> str | None:
    """data: URI of the team's logo file in app/logos/, or None if there isn't one."""
    for ext, mime in ((".svg", "image/svg+xml"), (".png", "image/png")):
        path = LOGOS / f"{abbreviation}{ext}"
        if path.exists():
            return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"
    return None


def logo_html(abbreviation: str, name: str) -> str:
    """The team's logo from app/logos/ if there is one, otherwise a badge with its abbreviation."""
    uri = logo_data_uri(abbreviation)
    if uri:
        return f"<img class='team-logo' src='{uri}' alt='{name} logo'>"
    return f"<div class='team-badge' aria-label='{name}'>{abbreviation}</div>"
