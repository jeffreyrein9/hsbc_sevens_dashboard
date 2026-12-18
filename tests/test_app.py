"""Smoke tests: every view of the Streamlit app renders without an exception."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(Path(__file__).resolve().parent.parent / "app" / "streamlit_app.py")
MARTS = Path(__file__).resolve().parent.parent / "data" / "marts"


def run(**params) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60)
    for k, v in params.items():
        at.query_params[k] = v
    at.run()
    assert not at.exception, at.exception
    return at


@pytest.mark.parametrize("comp", ["SVNS", "SVNS 2", "Championship"])
@pytest.mark.parametrize("gender", ["Men's", "Women's"])
def test_main_page(comp, gender):
    at = run(comp=comp, gender=gender)
    if comp == "Championship":
        assert any("Coming in April 2027" in h.value for h in at.header)


def test_every_team_page():
    team_ids = pd.read_csv(MARTS / "dim_team.csv", dtype={"team_id": str})["team_id"]
    for team_id in team_ids:
        at = run(team=team_id)
        assert at.title or at.markdown


def test_unknown_team():
    at = run(team="does-not-exist")
    assert at.error


def test_logo_file_used_when_present(tmp_path, monkeypatch):
    import sys
    sys.path.insert(0, str(Path(APP).parent))
    import data

    monkeypatch.setattr(data, "LOGOS", tmp_path)
    assert "team-badge" in data.logo_html("NZL", "New Zealand")
    (tmp_path / "NZL.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    html = data.logo_html("NZL", "New Zealand")
    assert "<img" in html and "image/svg+xml" in html


@pytest.mark.parametrize("gender", ["Men's", "Women's"])
@pytest.mark.parametrize("leg", ["Dubai", "Cape Town", "Nowhere"])
def test_main_page_one_leg(gender, leg):
    at = run(comp="SVNS", gender=gender, leg=leg)
    if leg != "Nowhere":
        assert any(f"Final placings at {leg}" in h.value for h in at.subheader)


def test_every_team_has_a_flag():
    import sys
    sys.path.insert(0, str(Path(APP).parent))
    import data

    styles = pd.read_csv(Path(APP).parent.parent / "data" / "seeds" / "team_styles.csv")
    for code, abbr in zip(styles["country_code"], styles["abbreviation"]):
        assert "<img class='team-flag'" in data.flag_html(code, abbr, abbr), abbr
    assert "team-badge" in data.flag_html("", "XYZ", "Nowhere")


def test_every_player_page():
    players = pd.read_csv(MARTS / "dim_player.csv", dtype={"player_id": str})["player_id"]
    for player_id in players.head(40):
        at = run(player=player_id)
        assert at.markdown


def test_player_page_from_team_and_unknown():
    pid = pd.read_csv(MARTS / "mart_player_leaders.csv", dtype={"player_id": str, "team_id": str}).iloc[0]
    at = run(player=pid["player_id"], team=pid["team_id"])
    assert any("Match log" in h.value for h in at.subheader)
    at = run(player="nobody")
    assert at.error


def _all_markdown(at: AppTest) -> str:
    return " ".join(m.value for m in at.markdown)


def test_card_icons_on_results_and_player_log():
    # Cape Town women's: one team had two yellows and a red in the same match.
    at = run(comp="SVNS", gender="Women's", leg="Cape Town")
    assert "rcard yr" in _all_markdown(at)
    # This player got 2 yellows and a red in one Cape Town match: split card plus "2+1".
    at = run(player="0211633b-78a5-43ea-b1b1-0fca182bc447")
    md = _all_markdown(at)
    assert "rcard yr" in md and "<small>2+1</small>" in md
    assert "kpi-cards" in md


def test_player_page_tournament_filter():
    pid = "0211633b-78a5-43ea-b1b1-0fca182bc447"
    at = run(player=pid)
    at.session_state[f"tournament-player-{pid}"] = "Cape Town"
    at.run()
    assert not at.exception, at.exception
    assert any(h.value == "Match log at Cape Town" for h in at.subheader)
