"""HSBC SVNS sevens dashboard.

Run from the repo root:
    streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import altair as alt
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
      .podium-card .medal {font-size: 1.8rem; line-height: 1;}
      .podium-card .sub {color: #6B7280; font-size: .85rem;}
      .podium-1 {border-top: 4px solid #D4AF37;} .podium-2 {border-top: 4px solid #A8A9AD;}
      .podium-3 {border-top: 4px solid #CD7F32;}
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

def latest_podium(finishes: pd.DataFrame) -> None:
    """Top 3 at the most recent tournament played."""
    podium = finishes[finishes["finish_place"] <= 3]
    if podium.empty:
        return
    latest = podium["event_number"].max()
    rows = podium[podium["event_number"] == latest].sort_values("finish_place")
    city = rows["event_city"].iloc[0]
    st.subheader(f"Top 3 at {city}")
    cols = st.columns(3)
    for col, r in zip(cols, rows.itertuples()):
        col.markdown(
            f"<div class='podium-card podium-{r.finish_place}'><div class='medal'>{MEDALS[r.finish_place]}</div>"
            f"<h4>{r.team_name}</h4><div class='sub'>{r.decided_in} · {winner_first(r.decider_score)}</div></div>",
            unsafe_allow_html=True,
        )


def winner_first(score: str) -> str:
    """'5-26' -> '26-5' so podium scores always read winner first."""
    try:
        a, b = (int(x) for x in str(score).split("-"))
    except ValueError:
        return str(score)
    return f"{max(a, b)}-{min(a, b)}"


def medal_table(standings: pd.DataFrame) -> None:
    medals = standings[(standings[["golds", "silvers", "bronzes"]].sum(axis=1)) > 0]
    if medals.empty:
        return
    medals = medals.sort_values(["golds", "silvers", "bronzes"], ascending=False)
    st.dataframe(
        medals[["team_name", "golds", "silvers", "bronzes"]].rename(columns={
            "team_name": "Team", "golds": "🥇 1st", "silvers": "🥈 2nd", "bronzes": "🥉 3rd"}),
        hide_index=True, width="stretch",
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
        latest_podium(finishes)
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
        hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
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

    if len(played) >= 1:
        standings_race(s, list(played["city"]))


def standings_race(s: pd.DataFrame, cities: list[str]) -> None:
    """Cumulative series points after each tournament, one line per team."""
    st.subheader("The race so far")
    st.caption("Series points after each tournament. Hover a line to see the team.")
    long = s.melt(id_vars=["team_name", "abbreviation"], value_vars=cities,
                  var_name="Tournament", value_name="Points")
    order = {c: i for i, c in enumerate(cities)}
    long["step"] = long["Tournament"].map(order)
    long = long.sort_values(["team_name", "step"])
    long["Series points"] = long.groupby("team_name")["Points"].cumsum()
    start = long.drop_duplicates("team_name").assign(Tournament="Start", step=-1, **{"Series points": 0})
    long = pd.concat([start, long])
    x_order = ["Start", *cities]

    hover = alt.selection_point(fields=["team_name"], on="pointerover", nearest=True, empty=True)
    base = alt.Chart(long).encode(
        x=alt.X("Tournament:N", sort=x_order, axis=alt.Axis(labelAngle=0, title=None)),
        y=alt.Y("Series points:Q", title="Series points"),
        color=alt.Color("team_name:N", legend=alt.Legend(title=None, orient="right")),
        tooltip=[alt.Tooltip("team_name:N", title="Team"), "Tournament:N",
                 alt.Tooltip("Points:Q", title="Earned"), "Series points:Q"],
    )
    lines = base.mark_line(point=True).encode(
        opacity=alt.condition(hover, alt.value(1), alt.value(0.15)),
        strokeWidth=alt.condition(hover, alt.value(3), alt.value(1.5)),
    ).add_params(hover)
    st.altair_chart(lines.properties(height=360), width="stretch")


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

    top_scorers_chart(p)

    view = p[["player_name", "team_name", "position", "matches", "starts", "replacement_apps",
              "non_playing_reserve", "points", "tries", "conversions", "conversion_rate", "team_id"]]
    st.caption("Click any column header to sort by it. Click a row to open the player's team.")
    event = st.dataframe(
        view.drop(columns="team_id"),
        hide_index=True, width="stretch", height=560,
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


def top_scorers_chart(p: pd.DataFrame, n: int = 10) -> None:
    """Horizontal bars for the top points scorers, split into try and kicking points."""
    top = p[p["points"] > 0].head(n).copy()
    if top.empty:
        return
    top["label"] = top["player_name"] + " (" + top["abbreviation"] + ")"
    top["Try points"] = top["tries"] * 5
    top["Kicking points"] = top["points"] - top["Try points"]
    long = top.melt(id_vars=["label", "points", "tries", "conversions"],
                    value_vars=["Try points", "Kicking points"], var_name="Source", value_name="Pts")
    chart = alt.Chart(long).mark_bar().encode(
        x=alt.X("Pts:Q", stack="zero", title="Points"),
        y=alt.Y("label:N", sort=list(top["label"]), title=None,
                axis=alt.Axis(labelLimit=260, labelOverlap=False)),
        color=alt.Color("Source:N", scale=alt.Scale(domain=["Try points", "Kicking points"],
                                                     range=["#C8102E", "#F2A3AE"]),
                        legend=alt.Legend(title=None, orient="top")),
        tooltip=[alt.Tooltip("label:N", title="Player"), alt.Tooltip("points:Q", title="Total points"),
                 "tries:Q", "conversions:Q"],
    )
    st.subheader(f"Top {len(top)} points scorers")
    st.altair_chart(chart.properties(height=alt.Step(26)), width="stretch")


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
    st.dataframe(view, hide_index=True, width="stretch", height=740)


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

    tournament = tournament_results(team_id, primary)
    st.divider()

    if tournament is None:
        st.subheader("Players · season")
    else:
        st.subheader(f"Matches at {tournament['event_city']}")
        tournament_matches(team_id, tournament["event_id"])
        st.subheader(f"Players at {tournament['event_city']}")
    player_table(team_id, None if tournament is None else tournament["event_id"])

    st.subheader("Against each opponent")
    opponent_chart(team_id)


TOURNAMENT_KEY = "tournament-pick"


def tournament_results(team_id: str, primary: str) -> pd.Series | None:
    """Chart + table of every tournament; clicking a row returns that tournament."""
    finishes = data["mart_finishes"]
    finishes = finishes[finishes["team_id"] == team_id].sort_values("event_number")
    if finishes.empty:
        st.info("No tournaments played yet.")
        return None
    tm = data["fact_team_match"]
    tm = tm[tm["team_id"] == team_id]
    rec = tm.groupby("event_id").agg(
        won=("result", lambda r: int((r == "W").sum())),
        lost=("result", lambda r: int((r == "L").sum())),
        points_for=("points_for", "sum"), points_against=("points_against", "sum"),
    ).reset_index()
    t = finishes.merge(rec, on="event_id", how="left")
    t["Finish"] = t["finish_place"].map(lambda n: f"{MEDALS.get(n, '')} {ordinal(n)}".strip())
    t["W-L"] = t["won"].astype(int).astype(str) + "-" + t["lost"].astype(int).astype(str)
    t["PD"] = t["points_for"] - t["points_against"]
    t["series_points_earned"] = t["series_points_earned"].fillna(0).astype(int)

    st.subheader("Tournament results")
    st.caption("Click a tournament to see its matches and player stats. Click it again to go back to the season.")
    left, right = st.columns([2, 3])
    with right:
        view = t[["event_city", "Finish", "series_points_earned", "W-L", "points_for", "points_against", "PD"]]
        nonce = st.session_state.get(f"{TOURNAMENT_KEY}-nonce", 0)
        event = st.dataframe(
            view, hide_index=True, width="stretch", on_select="rerun",
            selection_mode="single-row", key=f"{TOURNAMENT_KEY}-{team_id}-{nonce}",
            column_config={
                "event_city": "Tournament",
                "series_points_earned": st.column_config.NumberColumn("Series pts"),
                "points_for": "PF", "points_against": "PA",
                "PD": st.column_config.NumberColumn("PD", format="%+d"),
            },
        )
        picked = selected_row(event, t)
        if picked is not None and st.button("← Back to season view"):
            st.session_state[f"{TOURNAMENT_KEY}-nonce"] = nonce + 1
            st.rerun()
    with left:
        selected_city = None if picked is None else picked["event_city"]
        bars = alt.Chart(t).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
            x=alt.X("event_city:N", sort=list(t["event_city"]), title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("series_points_earned:Q", title="Series points", scale=alt.Scale(domain=[0, 22])),
            color=alt.value(primary),
            opacity=alt.value(1) if selected_city is None else alt.condition(
                alt.datum.event_city == selected_city, alt.value(1), alt.value(0.35)),
            tooltip=[alt.Tooltip("event_city:N", title="Tournament"), "Finish:N",
                     alt.Tooltip("series_points_earned:Q", title="Series pts"), "W-L:N"],
        )
        labels = bars.mark_text(dy=-8, fontWeight="bold").encode(text="Finish:N", color=alt.value("#111827"))
        st.altair_chart((bars + labels).properties(height=240), width="stretch")
    return picked


def tournament_matches(team_id: str, event_id: str) -> None:
    tm = data["fact_team_match"]
    tm = tm[(tm["team_id"] == team_id) & (tm["event_id"] == event_id)].sort_values("kickoff_utc")
    st.dataframe(
        pd.DataFrame({
            "Phase": tm["phase"],
            "Opponent": tm["opponent_id"].map(teams["short_name"]),
            "Result": tm["result"],
            "Score": tm["points_for"].astype(str) + " - " + tm["points_against"].astype(str),
            "Tries": tm["tries_for"].astype(str) + " - " + tm["tries_against"].astype(str),
        }),
        hide_index=True, width="stretch",
    )


def player_stats(team_id: str, event_id: str | None) -> pd.DataFrame:
    """Per-player totals for the season or one tournament (same rules as mart_player_leaders)."""
    f = data["fact_player_match"]
    f = f[f["team_id"] == team_id]
    if event_id is not None:
        f = f[f["event_id"] == event_id]
    if f.empty:
        return pd.DataFrame()
    g = f.assign(
        matches=f["is_in_matchday_squad"].astype(bool),
        starts=f["squad_role"].eq("Starter"),
        replacement_apps=f["squad_role"].eq("Replacement"),
        non_playing_reserve=f["squad_role"].eq("Non-Playing Reserve"),
    ).groupby("player_id")[["matches", "starts", "replacement_apps", "non_playing_reserve",
                             "points", "tries", "conversions", "missed_conversions"]].sum()
    g = g[g["matches"] > 0]
    attempts = g["conversions"] + g["missed_conversions"]
    g["conversion_rate"] = (g["conversions"] / attempts.where(attempts > 0)).round(3)
    players = data["dim_player"].set_index("player_id")[["player_name", "position"]]
    g = g.join(players).reset_index()
    return g.sort_values(["points", "tries", "player_name"], ascending=[False, False, True])


def player_table(team_id: str, event_id: str | None) -> None:
    players = player_stats(team_id, event_id)
    if players.empty:
        st.info("No player stats.")
        return
    st.dataframe(
        players[["player_name", "position", "matches", "starts", "points", "tries", "conversions",
                 "conversion_rate"]],
        hide_index=True, width="stretch", height=35 * (len(players) + 1) + 3,  # every row, no scrolling
        column_config={
            "player_name": st.column_config.TextColumn("Player", width="medium"),
            "position": st.column_config.TextColumn("Pos", width="small"),
            "matches": st.column_config.NumberColumn(
                "Apps", width="small",
                help="Matches named in the matchday 12 (starter or replacement). The API doesn't say "
                     "whether a replacement came on."),
            "starts": st.column_config.NumberColumn("Starts", width="small", help="Named in the starting 7"),
            "points": st.column_config.NumberColumn("Pts", width="small"),
            "tries": st.column_config.NumberColumn("Tries", width="small"),
            "conversions": st.column_config.NumberColumn("Cons", width="small"),
            "conversion_rate": st.column_config.ProgressColumn(
                "Conv %", min_value=0, max_value=1, format="percent", width="small"),
        },
    )


def opponent_chart(team_id: str) -> None:
    """Point difference against each opponent; click a bar to open that team."""
    h2h = data["mart_head_to_head"]
    h2h = h2h[h2h["team_id"] == team_id].sort_values("point_diff", ascending=False)
    if h2h.empty:
        st.info("No matches yet.")
        return
    h2h = h2h.assign(record=h2h["won"].astype(str) + "-" + h2h["lost"].astype(str))
    pick = alt.selection_point(fields=["opponent_id"], name="opponent")
    chart = alt.Chart(h2h).mark_bar(cornerRadius=3).encode(
        y=alt.Y("opponent_name:N", sort=list(h2h["opponent_name"]), title=None,
                axis=alt.Axis(labelLimit=200, labelOverlap=False)),
        x=alt.X("point_diff:Q", title="Point difference"),
        color=alt.condition(alt.datum.point_diff >= 0, alt.value("#15803D"), alt.value("#B91C1C")),
        tooltip=[alt.Tooltip("opponent_name:N", title="Opponent"), alt.Tooltip("record:N", title="W-L"),
                 alt.Tooltip("points_for:Q", title="PF"), alt.Tooltip("points_against:Q", title="PA"),
                 alt.Tooltip("point_diff:Q", title="PD", format="+d")],
    ).add_params(pick)
    st.caption("Season record against each team. Hover for W-L, PF and PA, or click a bar to open that team.")
    event = st.altair_chart(chart.properties(height=alt.Step(28)), width="stretch",
                            on_select="rerun", key=f"h2h-{team_id}")
    chosen = (event.selection.get("opponent") or []) if event else []
    if chosen and chosen[0].get("opponent_id"):
        go_to_team(str(chosen[0]["opponent_id"]))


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
