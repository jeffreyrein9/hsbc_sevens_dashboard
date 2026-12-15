"""HSBC SVNS sevens dashboard.

Run from the repo root:
    streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from data import CHAMPIONSHIP_DATE, COMPETITIONS, GENDERS, load, logo_data_uri, team_style

st.set_page_config(page_title="HSBC SVNS Sevens Dashboard", page_icon="🏉", layout="wide")

MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}
STAR = ("M0,-1L0.2245,-0.309L0.9511,-0.309L0.3633,0.118L0.5878,0.809L0,0.382L-0.5878,0.809"
        "L-0.3633,0.118L-0.9511,-0.309L-0.2245,-0.309Z")  # selected tournament marker on the race chart
NEUTRAL = "#334155"  # one bar colour on the main page; team colours stay on team pages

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
      .team-hero .team-flag {position: absolute; right: 2rem; top: 50%; transform: translateY(-50%);
                      height: 62%; max-width: 30%; border-radius: 6px;
                      box-shadow: 0 4px 14px rgba(0,0,0,.35); border: 2px solid rgba(255,255,255,.9);}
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


# --------------------------------------------------------------------------- tables

def table(frame: pd.DataFrame, **kwargs):
    """st.dataframe with every column left-aligned, so values sit under their headers."""
    config = dict(kwargs.pop("column_config", None) or {})
    for col in frame.columns:
        cfg = config.get(col)
        if isinstance(cfg, dict) and cfg.get("type_config", {}).get("type") == "progress":
            continue
        align = "left"
        if cfg is None or isinstance(cfg, str):
            label = cfg if isinstance(cfg, str) else col
            config[col] = st.column_config.Column(label, alignment=align)
        else:
            config[col] = {**cfg, "alignment": align}
    return st.dataframe(frame, column_config=config, **kwargs)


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
    table(
        medals[["team_name", "golds", "silvers", "bronzes"]].rename(columns={
            "team_name": "Team", "golds": "🥇 1st", "silvers": "🥈 2nd", "bronzes": "🥉 3rd"}),
        hide_index=True, width="stretch",
    )


def series_table(comp: str, gender: str) -> tuple[pd.DataFrame, list[str]]:
    """Standings in order, with one column of series points per tournament played so far."""
    s = data["mart_standings"]
    s = s[(s["competition"] == comp) & (s["gender"] == gender)].copy()
    finishes = data["mart_finishes"]
    finishes = finishes[(finishes["competition"] == comp) & (finishes["gender"] == gender)]
    events = data["events"]
    played = events[(events["competition"] == comp) & (events["gender"] == gender)]
    played = played[played["event_id"].isin(finishes["event_id"])].sort_values("start_date")
    cities = list(played["city"])
    per_event = s["event_points"].fillna("").astype(str).str.split("|")
    for i, city in enumerate(cities):
        s[city] = per_event.map(lambda pts, i=i: int(pts[i]) if len(pts) > i and pts[i] != "" else 0)
    s = s.sort_values(["series_position", "series_points"], ascending=[True, False], na_position="last")
    return s, cities


def leg_standings(comp: str, gender: str, leg: str, event_id: str) -> None:
    """Final placings at one tournament, with its podium."""
    finishes = data["mart_finishes"]
    finishes = finishes[finishes["event_id"] == event_id]
    latest_podium(finishes)
    tm = data["fact_team_match"]
    tm = tm[tm["event_id"] == event_id]
    rec = tm.groupby("team_id").agg(
        won=("result", lambda r: int((r == "W").sum())), lost=("result", lambda r: int((r == "L").sum())),
        points_for=("points_for", "sum"), points_against=("points_against", "sum")).reset_index()
    t = finishes.merge(rec, on="team_id", how="left").sort_values("finish_place")
    t["point_diff"] = t["points_for"] - t["points_against"]
    t["Finish"] = t["finish_place"].map(lambda n: f"{MEDALS.get(n, '')} {ordinal(n)}".strip())
    view = t[["Finish", "team_name", "series_points_earned", "won", "lost", "points_for", "points_against",
              "point_diff", "team_id"]]
    st.subheader(f"Final placings at {leg}")
    st.caption("Click a row to open that team's page.")
    event = table(
        view.drop(columns="team_id"), hide_index=True, width="stretch", on_select="rerun",
        selection_mode="single-row", key=f"leg-{event_id}",
        column_config={
            "team_name": "Team", "series_points_earned": st.column_config.NumberColumn("Series pts"),
            "won": "W", "lost": "L", "points_for": "PF", "points_against": "PA",
            "point_diff": st.column_config.NumberColumn("PD", format="%+d"),
        },
    )
    row = selected_row(event, view)
    if row is not None:
        go_to_team(row["team_id"])


def standings_tab(comp: str, gender: str, leg: str = "Season", event_id: str | None = None) -> None:
    if event_id is not None:
        leg_standings(comp, gender, leg, event_id)
        return
    s, cities = series_table(comp, gender)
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

    view = s[["series_position", "team_name", "series_points", *cities,
              "played", "won", "lost", "points_for", "points_against", "point_diff", "team_id"]]
    st.subheader("Series standings")
    st.caption("Click a row to open that team's page. Click a column header to sort.")
    event = table(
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

    if cities:
        st.subheader("The race so far")
        names = dict(zip(s["team_id"], s["team_name"]))
        focus = st.pills("Highlight a team", list(names), format_func=names.get, default=s["team_id"].iloc[0],
                         required=True, key=f"race-{comp}-{gender}")
        race_chart(s, cities, focus, key=f"race-chart-{comp}-{gender}")


def race_chart(s: pd.DataFrame, cities: list[str], focus_id: str, key: str,
               selected_city: str | None = None, pick_key: str | None = None) -> None:
    """Cumulative series points after each tournament. The focus team is coloured, the rest grey.

    With pick_key, clicking one of the focus team's dots stores that tournament in session_state[pick_key].
    """
    long = s.melt(id_vars=["team_name", "team_id"], value_vars=cities,
                  var_name="Tournament", value_name="Points")
    long["step"] = long["Tournament"].map({c: i for i, c in enumerate(cities)})
    long = long.sort_values(["team_name", "step"])
    long["Series points"] = long.groupby("team_name")["Points"].cumsum()
    start = long.drop_duplicates("team_name").assign(Tournament="Start", step=-1, Points=0,
                                                     **{"Series points": 0})
    long = pd.concat([start, long])
    long["is_focus"] = long["team_id"] == focus_id
    mine = long[long["is_focus"]]
    colour = team_colour(focus_id)

    x = alt.X("Tournament:N", sort=["Start", *cities], axis=alt.Axis(labelAngle=0, title=None, labelFontSize=12))
    top_of_axis = int(-(-long["Series points"].max() * 1.15 // 10) * 10) or 10  # same for every team
    y = alt.Y("Series points:Q", title="Series points", scale=alt.Scale(domain=[0, top_of_axis], nice=False))
    tooltip = [alt.Tooltip("team_name:N", title="Team"), "Tournament:N",
               alt.Tooltip("Points:Q", title="Earned"), "Series points:Q"]
    layers = []
    layers.append(alt.Chart(long[~long["is_focus"]]).mark_line(color="#D1D5DB", strokeWidth=1.5).encode(
        x=x, y=y, detail="team_name:N", tooltip=tooltip))
    layers.append(alt.Chart(mine).mark_line(color=colour, strokeWidth=4).encode(x=x, y=y))
    dot = alt.selection_point(fields=["Tournament"], name="dot")
    points = alt.Chart(mine).mark_circle(color=colour, size=110, opacity=1,
                                         cursor="pointer" if pick_key else "default").encode(
        x=x, y=y, tooltip=tooltip)
    layers.append(points.add_params(dot) if pick_key else points)
    if selected_city:
        layers.append(alt.Chart(mine[mine["Tournament"] == selected_city]).mark_point(
            shape=STAR, size=1500, filled=True, color=colour, stroke="white", strokeWidth=2.5,
            opacity=1).encode(x=x, y=y, tooltip=tooltip))
    layers.append(alt.Chart(mine[mine["step"] >= 0]).mark_text(
        dy=-20, fontWeight="bold", fontSize=13, color="#111827").encode(x=x, y=y, text="Series points:Q"))
    chart = alt.layer(*layers).properties(height=320).configure_view(stroke=None)

    if not pick_key:
        st.altair_chart(chart, width="stretch", key=key)
        return

    def on_click() -> None:
        state = st.session_state.get(key)
        picked = (state.selection.get("dot") or []) if state else []
        city = picked[0].get("Tournament") if picked else None
        if city and city != "Start":
            st.session_state[pick_key] = city

    st.altair_chart(chart, width="stretch", on_select=on_click, key=key)


def leaders_tab(comp: str, gender: str, leg: str, event_id: str | None) -> None:
    where = "" if event_id is None else f" at {leg}"
    if event_id is None:
        p = data["mart_player_leaders"]
        p = p[(p["competition"] == comp) & (p["gender"] == gender)].copy()
    else:
        p = player_stats(None, event_id)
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

    scorers_chart(p, key=f"{comp}-{gender}-{leg}", title="Top 10" + where, colour=NEUTRAL)

    view = p[["player_name", "team_name", "position", "matches", "starts", "replacement_apps",
              "points", "tries", "conversions", "conversion_rate", "team_id"]]
    st.caption("Click any column header to sort by it. Click a row to open the player's team.")
    event = table(
        view.drop(columns="team_id"),
        hide_index=True, width="stretch", height=560,
        on_select="rerun", selection_mode="single-row", key=f"leaders-{comp}-{gender}-{leg}",
        column_config={
            "player_name": "Player", "team_name": "Team", "position": "Position",
            "matches": st.column_config.NumberColumn("Matches", help="Starts + replacement selections"),
            "starts": st.column_config.NumberColumn("Starts", help="Named in the starting 7"),
            "replacement_apps": st.column_config.NumberColumn(
                "Replacement", help="Named as a replacement (the API doesn't say if they came on)"),
            "points": "Points", "tries": "Tries",
            "conversions": "Conversions",
            "conversion_rate": st.column_config.ProgressColumn(
                "Conversion %", min_value=0, max_value=1, format="percent"),
        },
    )
    row = selected_row(event, view)
    if row is not None:
        go_to_team(row["team_id"])


METRICS = {"Points": "points", "Tries": "tries", "Conversions": "conversions"}


def scorers_chart(p: pd.DataFrame, key: str, title: str, n: int = 10, badges: bool = True,
                  colour: str | None = None) -> None:
    """Top players for one metric, logo or abbreviation inside the bar.

    Bars use one colour when `colour` is given (main page), otherwise each player's team colour.
    """
    if p.empty:
        return
    st.subheader(title)
    label = st.pills("Rank by", list(METRICS), default="Points", required=True, key=f"metric-{key}")
    metric = METRICS[label]
    top = p[p[metric] > 0].sort_values([metric, "player_name"], ascending=[False, True]).head(n).copy()
    if top.empty:
        st.caption(f"No {label.lower()} yet.")
        return
    top["value"] = top[metric]
    top["tries_text"] = top["tries"].astype(str) + " (" + (top["tries"] * 5).astype(str) + " pts)"
    top["cons_text"] = top["conversions"].astype(str) + " (" + (top["conversions"] * 2).astype(str) + " pts)"
    attempts = top["conversions"] + top["missed_conversions"]
    top["conv_pct"] = (top["conversions"] / attempts.where(attempts > 0)).fillna(0)
    top["label"] = top["value"].astype(str)
    if metric == "conversions":
        top["label"] = top["label"] + "  (" + (top["conv_pct"] * 100).round().astype(int).astype(str) + "%)"
    top["colour"] = colour if colour else top["team_id"].map(team_colour)
    top["outline"] = top["colour"].map(lambda c: "#1F2937" if is_light(c) else c)
    top["text_colour"] = top["colour"].map(lambda c: "#111827" if is_light(c) else "#FFFFFF")
    top["logo"] = top["abbreviation"].map(logo_data_uri)
    biggest = top["value"].max()
    # Badges need room inside the bar; a short bar gets its badge in dark text instead.
    top.loc[top["value"] < biggest * 0.12, "text_colour"] = "#111827"

    y = alt.Y("player_name:N", sort=list(top["player_name"]), title=None,
              axis=alt.Axis(labelLimit=220, labelOverlap=False, domain=False, ticks=False, labelFontSize=12))
    x = alt.X("value:Q", axis=None, scale=alt.Scale(domain=[0, biggest * (1.2 if metric == "conversions" else 1.08)]))
    tooltip = [alt.Tooltip("player_name:N", title="Player"), alt.Tooltip("team_name:N", title="Team"),
               alt.Tooltip("points:Q", title="Points"),
               alt.Tooltip("tries_text:N", title="Tries"), alt.Tooltip("cons_text:N", title="Conversions"),
               alt.Tooltip("conv_pct:Q", title="Conversion %", format=".0%")]
    bars = alt.Chart(top).mark_bar(cornerRadiusEnd=4, strokeWidth=1).encode(
        x=x, y=y, color=alt.Color("colour:N", scale=None), stroke=alt.Stroke("outline:N", scale=None),
        tooltip=tooltip)
    totals = alt.Chart(top).mark_text(align="left", dx=6, fontWeight="bold", fontSize=12).encode(
        x=x, y=y, text="label:N", tooltip=tooltip)
    with_logo = top[top["logo"].notna()]
    without = top[top["logo"].isna()]
    badge_text = alt.Chart(without).mark_text(align="left", dx=6, fontWeight="bold", fontSize=11).encode(
        x=alt.datum(0), y=y, text="abbreviation:N", color=alt.Color("text_colour:N", scale=None))
    logos = alt.Chart(with_logo).mark_image(width=20, height=20, align="left").encode(
        x=alt.datum(0), y=y, url="logo:N")
    layers = [bars, totals, badge_text, logos] if badges else [bars, totals]
    chart = alt.layer(*layers).properties(height=alt.Step(30)).configure_view(stroke=None)
    st.altair_chart(chart, width="stretch")


def results_tab(comp: str, gender: str, leg: str, event_id: str | None) -> None:
    m = data["fact_match"]
    m = m[(m["competition"] == comp) & (m["gender"] == gender) & m["is_completed"]]
    if m.empty:
        st.info("No results yet.")
        return
    if event_id is None:
        cities = m.sort_values("event_number")["event_city"].unique().tolist()
        city = st.selectbox("Tournament", cities, index=len(cities) - 1)
        m = m[m["event_city"] == city]
    else:
        m = m[m["event_id"] == event_id]
    m = m.sort_values("match_number")
    name = teams["short_name"]
    view = pd.DataFrame({
        "Match": m["match_number"],
        "Phase": m["phase"],
        "Team A": m["team_a_id"].map(name),
        "Score": m["score_a"].astype(str) + " - " + m["score_b"].astype(str),
        "Team B": m["team_b_id"].map(name),
    })
    table(view, hide_index=True, width="stretch", height=740)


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

    # Season or one leg of the series; filters every tab.
    finishes = data["mart_finishes"]
    legs = (finishes[(finishes["competition"] == comp) & (finishes["gender"] == gender)]
            [["event_city", "event_number", "event_id"]].drop_duplicates().sort_values("event_number"))
    leg_ids = dict(zip(legs["event_city"], legs["event_id"]))
    leg_key = f"leg-{comp}-{gender}"
    wanted = st.query_params.get("leg", "Season")
    if st.session_state.get(leg_key) not in ["Season", *leg_ids]:
        st.session_state[leg_key] = wanted if wanted in leg_ids else "Season"
    if leg_ids:
        st.segmented_control("Show", ["Season", *leg_ids], key=leg_key)
    leg = st.session_state.get(leg_key) or "Season"
    st.query_params["leg"] = leg
    event_id = leg_ids.get(leg)

    t1, t2, t3 = st.tabs(["Standings", "Point leaders", "Results"])
    with t1:
        standings_tab(comp, gender, leg, event_id)
    with t2:
        leaders_tab(comp, gender, leg, event_id)
    with t3:
        results_tab(comp, gender, leg, event_id)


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

    # Team background: a banner in the team's colours, with its flag on the right.
    accent = team_colour(team_id)  # drawable on white (Fiji's white primary falls back to black)
    hero_text = "#111827" if is_light(primary) else "#FFFFFF"
    st.markdown(
        f"<style>.team-hero {{background: linear-gradient(120deg, {primary} 0%, {secondary} 100%);}}"
        f".team-hero h1, .team-hero p {{color: {hero_text} !important;}}"
        f"[data-testid='stButtonGroup'] button[aria-checked='true'] "
        f"{{background: {accent}1A !important; border-color: {accent} !important; color: {secondary if is_light(accent) else accent} !important;}}"
        f"</style>",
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

    finishes = data["mart_finishes"]
    finishes = finishes[finishes["team_id"] == team_id].sort_values("event_number")
    cities = list(finishes["event_city"])
    pick_key = f"tournament-{team_id}"
    if st.session_state.get(pick_key) not in ["Season", *cities]:
        st.session_state[pick_key] = "Season"
    if cities:
        st.segmented_control("Show", ["Season", *cities], key=pick_key,
                             help="Pick a tournament, or click its dot in the race chart.")
    choice = st.session_state.get(pick_key) or "Season"
    tournament = None if choice == "Season" else finishes[finishes["event_city"] == choice].iloc[0]

    kpi_cards(team_id, row, tournament)
    if cities and not row.empty:
        series, played = series_table(row["competition"].iloc[0], row["gender"].iloc[0])
        st.subheader("The race so far")
        st.caption("Series points after each tournament against the rest of the field. "
                   "Click a dot to show that tournament.")
        race_chart(series, played, team_id, key=f"race-{team_id}-{choice}",
                   selected_city=None if choice == "Season" else choice, pick_key=pick_key)
    st.divider()

    event_id = None if tournament is None else tournament["event_id"]
    where = "" if tournament is None else f" at {choice}"
    players = player_stats(team_id, event_id)
    scorers_chart(players, key=f"team-{team_id}", title=f"Top scorers{where}", badges=False)
    st.subheader(f"Players{where}")
    player_table(players, accent)
    if tournament is not None:
        st.subheader(f"Matches{where}")
        tournament_matches(team_id, event_id)
    st.subheader(f"Against each opponent{where}")
    opponent_table(team_id, event_id)


def kpi_cards(team_id: str, standings_row: pd.DataFrame, tournament: pd.Series | None) -> None:
    """Season KPIs, or the same KPIs for one tournament when one is picked."""
    tm = data["fact_team_match"]
    tm = tm[tm["team_id"] == team_id]
    if tournament is not None:
        tm = tm[tm["event_id"] == tournament["event_id"]]
    won, lost = int((tm["result"] == "W").sum()), int((tm["result"] == "L").sum())
    pf, pa = int(tm["points_for"].sum()), int(tm["points_against"].sum())
    k = st.columns(6)
    if tournament is None:
        if standings_row.empty:
            return
        r = standings_row.iloc[0]
        k[0].metric("Series points", int(r["series_points"]))
        k[5].metric("Podiums (1st/2nd/3rd)", f"{int(r['golds'])} / {int(r['silvers'])} / {int(r['bronzes'])}")
    else:
        pts = tournament["series_points_earned"]
        k[0].metric("Series points earned", "-" if pd.isna(pts) else int(pts))
        place = int(tournament["finish_place"])
        k[5].metric("Finish", f"{MEDALS.get(place, '')} {ordinal(place)}".strip())
    k[1].metric("Record (W-L)", f"{won}-{lost}")
    k[2].metric("Points for", pf)
    k[3].metric("Points against", pa)
    k[4].metric("Point difference", f"{pf - pa:+d}")


def tournament_matches(team_id: str, event_id: str) -> None:
    tm = data["fact_team_match"]
    tm = tm[(tm["team_id"] == team_id) & (tm["event_id"] == event_id)].sort_values("kickoff_utc")
    table(
        pd.DataFrame({
            "Phase": tm["phase"],
            "Opponent": tm["opponent_id"].map(teams["short_name"]),
            "Result": tm["result"],
            "Score": tm["points_for"].astype(str) + " - " + tm["points_against"].astype(str),
            "Tries": tm["tries_for"].astype(str) + " - " + tm["tries_against"].astype(str),
        }),
        hide_index=True, width="stretch",
    )


def player_stats(team_id: str | None, event_id: str | None) -> pd.DataFrame:
    """Per-player totals for a team and/or one tournament (same rules as mart_player_leaders)."""
    f = data["fact_player_match"]
    if team_id is not None:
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
    ).groupby(["player_id", "team_id"])[["matches", "starts", "replacement_apps", "non_playing_reserve",
                             "points", "tries", "conversions", "missed_conversions"]].sum()
    g = g[g["matches"] > 0]
    attempts = g["conversions"] + g["missed_conversions"]
    g["conversion_rate"] = (g["conversions"] / attempts.where(attempts > 0)).round(3)
    players = data["dim_player"].set_index("player_id")[["player_name", "position"]]
    g = g.reset_index().join(players, on="player_id")
    g["team_name"] = g["team_id"].map(teams["short_name"])
    g["abbreviation"] = g["team_id"].map(teams["abbreviation"])
    return g.sort_values(["points", "tries", "player_name"], ascending=[False, False, True])


def player_table(players: pd.DataFrame, colour: str) -> None:
    if players.empty:
        st.info("No player stats.")
        return
    table(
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
                "Conv %", min_value=0, max_value=1, format="percent", width="small", color=colour),
        },
    )


def opponent_table(team_id: str, event_id: str | None) -> None:
    """Record against each opponent (season or one tournament); click a row to open that team."""
    tm = data["fact_team_match"]
    tm = tm[tm["team_id"] == team_id]
    if event_id is not None:
        tm = tm[tm["event_id"] == event_id]
    if tm.empty:
        st.info("No matches yet.")
        return
    h2h = tm.groupby("opponent_id").agg(
        played=("result", "size"),
        won=("result", lambda r: int((r == "W").sum())),
        lost=("result", lambda r: int((r == "L").sum())),
        points_for=("points_for", "sum"), points_against=("points_against", "sum"),
    ).reset_index()
    h2h["point_diff"] = h2h["points_for"] - h2h["points_against"]
    h2h["opponent_name"] = h2h["opponent_id"].map(teams["short_name"])
    h2h = h2h.sort_values(["point_diff", "opponent_name"], ascending=[False, True])
    view = h2h[["opponent_name", "played", "won", "lost", "points_for", "points_against", "point_diff",
                "opponent_id"]]
    st.caption("Click a row to open that team's page.")
    event = table(
        view.drop(columns="opponent_id"),
        hide_index=True, width="stretch", height=35 * (len(view) + 1) + 3,
        on_select="rerun", selection_mode="single-row", key=f"h2h-{team_id}-{event_id}",
        column_config={
            "opponent_name": "Opponent", "played": "P", "won": "W", "lost": "L",
            "points_for": "PF", "points_against": "PA",
            "point_diff": st.column_config.NumberColumn("PD", format="%+d"),
        },
    )
    sel = selected_row(event, view)
    if sel is not None:
        go_to_team(sel["opponent_id"])


def team_colour(team_id: str) -> str:
    """Colour for drawing a team on a white page: its primary, or its secondary if the primary is near white."""
    if team_id not in teams.index:
        return "#C8102E"
    primary, secondary, _ = team_style(teams.loc[team_id])
    return secondary if luminance(primary) > 220 else primary


def luminance(hex_colour: str) -> float:
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.299 * r + 0.587 * g + 0.114 * b


def is_light(hex_colour: str) -> bool:
    return luminance(hex_colour) > 150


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
