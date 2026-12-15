"""HSBC SVNS sevens dashboard.

Run from the repo root:
    streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from data import CHAMPIONSHIP_DATE, COMPETITIONS, GENDERS, load, team_style

st.set_page_config(page_title="HSBC SVNS Sevens Dashboard", page_icon="🏉", layout="wide")

MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}

st.markdown(
    """
    <style>
      .block-container {padding-top: 2rem; max-width: 1200px;}
      .podium-card {border: 1px solid rgba(0,0,0,.08); border-radius: 12px; padding: .8rem 1rem;
                    background: rgba(255,255,255,.85);}
      .podium-card h4 {margin: 0 0 .4rem 0; font-size: 1rem;}
      .podium-card div {font-size: .95rem; line-height: 1.6;}
      .team-hero {border-radius: 16px; padding: 2rem 2rem 1.6rem; color: white; margin-bottom: 1rem;
                  position: relative; overflow: hidden;}
      .team-hero h1 {color: white; margin: 0; font-size: 2.6rem;}
      .team-hero p {margin: .2rem 0 0; opacity: .9;}
      .team-hero .team-logo {position: absolute; right: 2rem; top: 50%; transform: translateY(-50%);
                      height: 78%; max-width: 30%; object-fit: contain;
                      filter: drop-shadow(0 4px 12px rgba(0,0,0,.35));}
      .team-hero .team-badge {position: absolute; right: 2rem; top: 50%; transform: translateY(-50%);
                      width: 104px; height: 104px; border-radius: 50%; display: flex;
                      align-items: center; justify-content: center; font-weight: 700; font-size: 1.7rem;
                      letter-spacing: .05em; color: white; border: 3px solid rgba(255,255,255,.85);
                      background: rgba(255,255,255,.12);}
      .footnote {color: #6B7280; font-size: .8rem;}
    </style>
    """,
    unsafe_allow_html=True,
)

data = load()
teams = data["dim_team"].set_index("team_id")


# --------------------------------------------------------------------------- navigation

def go_to_team(team_id: str) -> None:
    st.query_params["team"] = str(team_id)
    st.rerun()


def back_to_main() -> None:
    st.query_params.pop("team", None)
    st.rerun()


def selected_row(event, frame: pd.DataFrame) -> pd.Series | None:
    rows = event.selection.rows if event and event.selection else []
    return frame.iloc[rows[0]] if rows else None


# --------------------------------------------------------------------------- main page

def podium_strip(finishes: pd.DataFrame) -> None:
    podium = finishes[finishes["finish_place"] <= 3]
    if podium.empty:
        return
    st.subheader("Top 3 at each tournament")
    events = podium.sort_values("event_number")["event_city"].unique()
    cols = st.columns(len(events))
    for col, city in zip(cols, events):
        rows = podium[podium["event_city"] == city].sort_values("finish_place")
        lines = "".join(f"<div>{MEDALS[r.finish_place]} {r.team_name}</div>" for r in rows.itertuples())
        col.markdown(f"<div class='podium-card'><h4>{city}</h4>{lines}</div>", unsafe_allow_html=True)


def medal_table(standings: pd.DataFrame) -> None:
    medals = standings[(standings[["golds", "silvers", "bronzes"]].sum(axis=1)) > 0]
    if medals.empty:
        return
    medals = medals.sort_values(["golds", "silvers", "bronzes"], ascending=False)
    st.dataframe(
        medals[["team_name", "golds", "silvers", "bronzes"]].rename(columns={
            "team_name": "Team", "golds": "🥇 1st", "silvers": "🥈 2nd", "bronzes": "🥉 3rd"}),
        hide_index=True, use_container_width=True,
    )


def standings_tab(comp: str, gender: str) -> None:
    s = data["mart_standings"]
    s = s[(s["competition"] == comp) & (s["gender"] == gender)].copy()
    finishes = data["mart_finishes"]
    finishes = finishes[(finishes["competition"] == comp) & (finishes["gender"] == gender)]
    if s.empty:
        st.info("No standings published yet.")
        return
    if finishes.empty:
        st.info(f"No {comp} tournaments have been played yet. The table fills in after the first one.")

    left, right = st.columns([5, 3])
    with left:
        podium_strip(finishes)
    with right:
        if not finishes.empty:
            st.subheader("Medal table")
            medal_table(s)

    # One column of series points per tournament played so far.
    events = data["events"]
    played = events[(events["competition"] == comp) & (events["gender"] == gender)]
    played = played[played["event_id"].isin(finishes["event_id"])].sort_values("start_date")
    per_event = s["event_points"].fillna("").astype(str).str.split("|")
    for i, city in enumerate(played["city"]):
        s[city] = per_event.map(lambda pts, i=i: int(pts[i]) if len(pts) > i and pts[i] != "" else 0)

    s = s.sort_values(["series_position", "series_points"], ascending=[True, False], na_position="last")
    view = s[["series_position", "team_name", "series_points", *played["city"],
              "played", "won", "lost", "points_for", "points_against", "point_diff", "team_id"]]
    st.subheader("Series standings")
    st.caption("Click a row to open that team's page. Click a column header to sort.")
    event = st.dataframe(
        view.drop(columns="team_id"),
        hide_index=True, use_container_width=True, on_select="rerun", selection_mode="single-row",
        key=f"standings-{comp}-{gender}",
        column_config={
            "series_position": st.column_config.NumberColumn("Pos", width="small"),
            "team_name": "Team",
            "series_points": st.column_config.NumberColumn("Series pts"),
            "played": "P", "won": "W", "lost": "L",
            "points_for": "PF", "points_against": "PA",
            "point_diff": st.column_config.NumberColumn("PD", format="%+d"),
        },
    )
    row = selected_row(event, view)
    if row is not None:
        go_to_team(row["team_id"])


def leaders_tab(comp: str, gender: str) -> None:
    p = data["mart_player_leaders"]
    p = p[(p["competition"] == comp) & (p["gender"] == gender)].copy()
    if p.empty:
        st.info("No player stats yet for this competition.")
        return

    c1, c2, c3 = st.columns([2, 2, 1])
    search = c1.text_input("Search players", placeholder="Name...")
    team_names = sorted(p["team_name"].unique())
    picked = c2.multiselect("Teams", team_names)
    min_points = c3.number_input("Min points", min_value=0, value=0, step=5)

    if search:
        p = p[p["player_name"].str.contains(search, case=False, na=False)]
    if picked:
        p = p[p["team_name"].isin(picked)]
    p = p[p["points"] >= min_points].sort_values(["points", "tries"], ascending=False)

    view = p[["player_name", "team_name", "position", "matches", "starts", "replacement_apps",
              "non_playing_reserve", "points", "tries", "conversions", "conversion_rate", "team_id"]]
    st.caption("Click any column header to sort by it. Click a row to open the player's team.")
    event = st.dataframe(
        view.drop(columns="team_id"),
        hide_index=True, use_container_width=True, height=560,
        on_select="rerun", selection_mode="single-row", key=f"leaders-{comp}-{gender}",
        column_config={
            "player_name": "Player", "team_name": "Team", "position": "Position",
            "matches": st.column_config.NumberColumn("Matches", help="Starts + replacement selections"),
            "starts": st.column_config.NumberColumn("Starts", help="Named in the starting 7"),
            "replacement_apps": st.column_config.NumberColumn(
                "Replacement", help="Named as a replacement (the API doesn't say if they came on)"),
            "non_playing_reserve": st.column_config.NumberColumn(
                "Non-playing reserve", help="Travelling reserve, not in the matchday 12"),
            "points": "Points", "tries": "Tries",
            "conversions": "Conversions",
            "conversion_rate": st.column_config.ProgressColumn(
                "Conversion %", min_value=0, max_value=1, format="percent"),
        },
    )
    row = selected_row(event, view)
    if row is not None:
        go_to_team(row["team_id"])


def results_tab(comp: str, gender: str) -> None:
    m = data["fact_match"]
    m = m[(m["competition"] == comp) & (m["gender"] == gender) & m["is_completed"]]
    if m.empty:
        st.info("No results yet.")
        return
    cities = m.sort_values("event_number")["event_city"].unique().tolist()
    city = st.selectbox("Tournament", cities, index=len(cities) - 1)
    m = m[m["event_city"] == city].sort_values("match_number")
    name = teams["short_name"]
    view = pd.DataFrame({
        "Match": m["match_number"],
        "Phase": m["phase"],
        "Team A": m["team_a_id"].map(name),
        "Score": m["score_a"].astype(str) + " - " + m["score_b"].astype(str),
        "Team B": m["team_b_id"].map(name),
    })
    st.dataframe(view, hide_index=True, use_container_width=True, height=740)


def main_page() -> None:
    st.title("🏉 HSBC SVNS Sevens Dashboard")
    st.caption("Standings, point leaders and team pages for the 2026/27 HSBC SVNS series, refreshed daily.")

    c1, c2 = st.columns([2, 1])
    default_comp = st.query_params.get("comp", "SVNS")
    comp = c1.segmented_control(
        "Competition", COMPETITIONS,
        default=default_comp if default_comp in COMPETITIONS else "SVNS", key="comp") or "SVNS"
    default_gender = st.query_params.get("gender", "Men's")
    gender_label = c2.segmented_control(
        "Series", list(GENDERS),
        default=default_gender if default_gender in GENDERS else "Men's", key="gender") or "Men's"
    st.query_params.update({"comp": comp, "gender": gender_label})
    gender = GENDERS[gender_label]

    if comp == "Championship":
        st.divider()
        st.header(f"Coming in {CHAMPIONSHIP_DATE}")
        st.write("The HSBC SVNS Championship is played after SVNS and SVNS 2 finish. "
                 "This tab fills in automatically once its results are published.")
        return

    t1, t2, t3 = st.tabs(["Standings", "Point leaders", "Results"])
    with t1:
        standings_tab(comp, gender)
    with t2:
        leaders_tab(comp, gender)
    with t3:
        results_tab(comp, gender)


# --------------------------------------------------------------------------- team page

def team_page(team_id: str) -> None:
    if team_id not in teams.index:
        st.error("Team not found.")
        if st.button("← Back to dashboard"):
            back_to_main()
        return
    team = teams.loc[team_id]
    primary, secondary, logo = team_style(team)
    gender_label = "Men's" if team["gender"] == "men" else "Women's"

    # Team background: a banner in the team's colours, with its logo on the right.
    st.markdown(
        f"<style>.team-hero {{background: linear-gradient(120deg, {primary} 0%, {secondary} 100%);}}</style>",
        unsafe_allow_html=True,
    )

    if st.button("← Back to dashboard"):
        back_to_main()

    standings = data["mart_standings"]
    row = standings[standings["team_id"] == team_id]
    comp = row["competition"].iloc[0] if not row.empty else "SVNS"
    position = row["series_position"].iloc[0] if not row.empty else None
    pos_text = f"Series position: {int(position)}" if pd.notna(position) else "Series position: -"
    st.markdown(
        f"<div class='team-hero'><h1>{team['short_name']}</h1>"
        f"<p>{gender_label} · {comp} · {pos_text}</p>{logo}</div>",
        unsafe_allow_html=True,
    )

    if not row.empty:
        r = row.iloc[0]
        k = st.columns(6)
        k[0].metric("Series points", int(r["series_points"]))
        k[1].metric("Record (W-L)", f"{int(r['won'])}-{int(r['lost'])}")
        k[2].metric("Points for", int(r["points_for"]))
        k[3].metric("Points against", int(r["points_against"]))
        k[4].metric("Point difference", f"{int(r['point_diff']):+d}")
        k[5].metric("Podiums (1st/2nd/3rd)", f"{int(r['golds'])} / {int(r['silvers'])} / {int(r['bronzes'])}")

    finishes = data["mart_finishes"]
    finishes = finishes[finishes["team_id"] == team_id].sort_values("event_number")
    if not finishes.empty:
        st.subheader("Finishes")
        cols = st.columns(max(len(finishes), 1))
        for col, f in zip(cols, finishes.itertuples()):
            place = MEDALS.get(f.finish_place, "")
            pts = "" if pd.isna(f.series_points_earned) else f" · {int(f.series_points_earned)} pts"
            col.markdown(f"<div class='podium-card'><h4>{f.event_city}</h4>"
                         f"<div>{place} {ordinal(f.finish_place)} place{pts}</div></div>",
                         unsafe_allow_html=True)

    left, right = st.columns([1, 1])
    with left:
        st.subheader("Players")
        players = data["mart_player_leaders"]
        players = players[players["team_id"] == team_id].sort_values(["points", "tries"], ascending=False)
        st.dataframe(
            players[["player_name", "position", "matches", "starts", "replacement_apps", "non_playing_reserve",
                     "points", "tries", "conversions", "conversion_rate"]],
            hide_index=True, use_container_width=True,
            column_config={
                "player_name": "Player", "position": "Position",
                "matches": st.column_config.NumberColumn("Matches", help="Starts + replacement selections"),
                "starts": st.column_config.NumberColumn("Starts", help="Named in the starting 7"),
                "replacement_apps": st.column_config.NumberColumn(
                    "Replacement", help="Named as a replacement (the API doesn't say if they came on)"),
                "non_playing_reserve": st.column_config.NumberColumn(
                    "Non-playing reserve", help="Travelling reserve, not in the matchday 12"),
                "points": "Points", "tries": "Tries", "conversions": "Conversions",
                "conversion_rate": st.column_config.ProgressColumn(
                    "Conversion %", min_value=0, max_value=1, format="percent"),
            },
        )
    with right:
        st.subheader("Against each opponent")
        h2h = data["mart_head_to_head"]
        h2h = h2h[h2h["team_id"] == team_id].sort_values(["point_diff"], ascending=False)
        h2h_view = h2h[["opponent_name", "played", "won", "lost", "points_for", "points_against",
                        "point_diff", "opponent_id"]]
        event = st.dataframe(
            h2h_view.drop(columns="opponent_id"),
            hide_index=True, use_container_width=True, on_select="rerun",
            selection_mode="single-row", key=f"h2h-{team_id}",
            column_config={
                "opponent_name": "Opponent", "played": "P", "won": "W", "lost": "L",
                "points_for": "PF", "points_against": "PA",
                "point_diff": st.column_config.NumberColumn("PD", format="%+d"),
            },
        )
        sel = selected_row(event, h2h_view)
        if sel is not None:
            go_to_team(sel["opponent_id"])

    st.subheader("Results")
    tm = data["fact_team_match"]
    tm = tm[tm["team_id"] == team_id].sort_values("kickoff_utc", ascending=False)
    st.dataframe(
        pd.DataFrame({
            "Tournament": tm["event_city"],
            "Phase": tm["phase"],
            "Opponent": tm["opponent_id"].map(teams["short_name"]),
            "Result": tm["result"],
            "Score": tm["points_for"].astype(str) + " - " + tm["points_against"].astype(str),
        }),
        hide_index=True, use_container_width=True,
    )


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


# --------------------------------------------------------------------------- entry

team_param = st.query_params.get("team")
if team_param:
    team_page(str(team_param))
else:
    main_page()

st.markdown(
    "<p class='footnote'>Data: World Rugby's public API behind svns.com, refreshed daily. "
    "An independent portfolio project, not affiliated with World Rugby or HSBC. "
    "Team names and emblems belong to their national unions.</p>",
    unsafe_allow_html=True,
)
