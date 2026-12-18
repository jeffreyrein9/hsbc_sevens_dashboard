"""HSBC SVNS sevens dashboard.

Run from the repo root:
    streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import html
from urllib.parse import urlencode

import altair as alt
import requests
import pandas as pd
import streamlit as st

from data import CHAMPIONSHIP_DATE, COMPETITIONS, GENDERS, load, logo_data_uri, team_style

st.set_page_config(page_title="HSBC SVNS Dashboard", page_icon="🏉", layout="wide")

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
      .updated {color: #6B7280; font-size: .85rem; margin-top: -.6rem;}
      /* Phones: smaller title and banner, flag tucked into the corner, KPI cards three to a row. */
      @media (max-width: 640px) {
        h1 {font-size: 1.9rem !important;}
        .team-hero {padding: 1.2rem 1.2rem 1rem;}
        .team-hero h1 {font-size: 1.7rem !important; padding-right: 4.5rem;}
        .team-hero p {font-size: .85rem; padding-right: 0;}
        .team-hero .team-flag {top: 1rem; right: 1rem; transform: none; height: 2.4rem; max-width: 4rem;}
        .team-hero .team-badge {top: 1rem; right: 1rem; transform: none; width: 3.2rem; height: 3.2rem;
                                font-size: .9rem;}
        [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) {flex-wrap: wrap; gap: .5rem 0;}
        [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) > [data-testid="stColumn"] {
            min-width: 33% !important; flex: 1 1 33% !important; width: 33% !important;}
        [data-testid="stMetricValue"] {font-size: 1.5rem !important;}
        [data-testid="stMetricLabel"] p {font-size: .75rem !important;}
        .tbl table {font-size: .8rem;}
        .tbl th, .tbl td {padding: .4rem .5rem;}
      }
      .tbl {overflow: auto; border: 1px solid rgba(49,51,63,.12); border-radius: .5rem; margin-bottom: 1rem;}
      .tbl table {width: 100%; border-collapse: collapse; font-size: .9rem; margin: 0;}
      .tbl th, .tbl td {padding: .45rem .7rem; border: none; border-bottom: 1px solid rgba(49,51,63,.08);
                        white-space: nowrap;}
      .tbl th {position: sticky; top: 0; background: #F8F9FB; color: #5B6170; font-weight: 600; z-index: 1;}
      .tbl tbody tr:hover {background: rgba(49,51,63,.04);}
      .tbl .l {text-align: left;} .tbl .c {text-align: center;}
      .tbl a {color: inherit; text-decoration: none;} .tbl td a {font-weight: 600;}
      .tbl td a:hover {text-decoration: underline;}
      .tbl .bar {display: inline-block; width: 60px; height: 6px; background: #ECEEF2; border-radius: 3px;
                 vertical-align: middle; margin-right: .4rem; overflow: hidden;}
      .tbl .bar span {display: block; height: 100%;}
      .tbl small {color: #5B6170;}
      /* Yellow / red card icons; a match with both gets one card split corner to corner. */
      .cards {display: inline-flex; align-items: center; gap: 3px; margin-left: .4rem; vertical-align: -2px;}
      .rcard {display: inline-block; width: 10px; height: 14px; border-radius: 2px;
              box-shadow: 0 0 0 1px rgba(0,0,0,.18);}
      .rcard.y {background: #FACC15;} .rcard.r {background: #DC2626;}
      .rcard.yr {background: linear-gradient(135deg, #FACC15 0 50%, #DC2626 50% 100%);}
      .cards small {font-size: .72rem; color: #5B6170; margin-left: 1px;}
      .kpi-cards {font-family: inherit;}
      .kpi-cards .lbl {font-size: .875rem; color: rgb(49,51,63); padding-top: 3px; margin-bottom: .25rem;}
      .kpi-cards .val {font-size: 2.25rem; line-height: 1.2; display: flex; align-items: center; gap: .9rem;}
      .kpi-cards .val span {display: inline-flex; align-items: center; gap: .35rem;}
      .kpi-cards .rcard {width: 17px; height: 24px; border-radius: 3px;}
      @media (max-width: 640px) {
        .kpi-cards .val {font-size: 1.5rem; gap: .6rem;}
        .kpi-cards .lbl {font-size: .75rem;}
        .kpi-cards .rcard {width: 12px; height: 17px;}
      }
    </style>
    """,
    unsafe_allow_html=True,
)

data = load()
teams = data["dim_team"].set_index("team_id")


# --------------------------------------------------------------------------- tables

def table(frame: pd.DataFrame, column_config: dict | None = None, left: int = 1,
          link: tuple[str, str] | None = None, player_link: bool = False, sort_key: str | None = None,
          max_height: int | None = None, html_cols: tuple[str, ...] = (), **_ignored) -> None:
    """An HTML table: the first `left` columns left-aligned, every other header and value centred.

    Streamlit's own grid can't centre headers, so tables are drawn as HTML.
    link=(id_col, name_col) turns name_col into a link to that team's page (id_col is not shown).
    player_link=True links player_name to that player's page (player_id is not shown).
    sort_key makes headers clickable; the sort column and direction live in the URL.
    html_cols are trusted HTML built by this app (e.g. card icons) and are not escaped.
    """
    config = column_config or {}
    hidden = ({link[0]} if link else set()) | ({"player_id"} if player_link else set())
    cols = [c for c in frame.columns if c not in hidden]
    frame = frame.copy()

    sort_col = sort_dir = None
    if sort_key:
        sort_col = st.query_params.get(f"{sort_key}_sort")
        sort_dir = st.query_params.get(f"{sort_key}_dir", "desc")
        if sort_col in cols:
            frame = frame.sort_values(sort_col, ascending=sort_dir == "asc", na_position="last", kind="stable")

    def label_of(col):
        cfg = config.get(col, col)
        return cfg if isinstance(cfg, str) else (cfg.get("label") or col)

    def help_of(col):
        cfg = config.get(col)
        return cfg.get("help") if isinstance(cfg, dict) else None

    def kind_of(col):
        cfg = config.get(col)
        tc = cfg.get("type_config", {}) if isinstance(cfg, dict) else {}
        return tc.get("type"), tc.get("format"), tc.get("color")

    head = []
    for i, col in enumerate(cols):
        align = "l" if i < left else "c"
        tip = f" title='{html.escape(help_of(col))}'" if help_of(col) else ""
        text = html.escape(label_of(col))
        if sort_key:
            new_dir = "asc" if (sort_col == col and sort_dir == "desc") else "desc"
            arrow = (" ▼" if sort_dir == "desc" else " ▲") if sort_col == col else ""
            text = f"<a href='{url_with(**{f'{sort_key}_sort': col, f'{sort_key}_dir': new_dir})}' " \
                   f"target='_self'>{text}{arrow}</a>"
        head.append(f"<th class='{align}'{tip}>{text}</th>")

    body = []
    for _, row in frame.iterrows():
        cells = []
        for i, col in enumerate(cols):
            align = "l" if i < left else "c"
            value = row[col]
            kind, fmt, colour = kind_of(col)
            if pd.isna(value):
                cell = ""
            elif col in html_cols:
                cell = str(value)
            elif kind == "progress":
                pct = max(0.0, min(1.0, float(value)))
                cell = (f"<div class='bar'><span style='width:{pct * 100:.0f}%;background:{colour or '#C8102E'}'>"
                        f"</span></div><small>{pct * 100:.0f}%</small>")
            elif fmt == "%+d":
                cell = f"{int(value):+d}"
            elif isinstance(value, float) and value.is_integer():
                cell = str(int(value))
            else:
                cell = html.escape(str(value))
            if link and col == link[1] and pd.notna(row[link[0]]):
                cell = f"<a href='{url_with(team=row[link[0]], player='')}' target='_self'>{cell}</a>"
            if player_link and col == "player_name" and pd.notna(row.get("player_id")):
                cell = f"<a href='{url_with(player=row['player_id'])}' target='_self'>{cell}</a>"
            cells.append(f"<td class='{align}'>{cell}</td>")
        body.append("<tr>" + "".join(cells) + "</tr>")

    style = f" style='max-height:{max_height}px'" if max_height else ""
    st.markdown(f"<div class='tbl'{style}><table><thead><tr>{''.join(head)}</tr></thead>"
                f"<tbody>{''.join(body)}</tbody></table></div>", unsafe_allow_html=True)


def url_with(**params) -> str:
    """A link to this app with the current query parameters plus the given ones."""
    merged = {k: st.query_params.get(k) for k in st.query_params} | {k: str(v) for k, v in params.items()}
    return "?" + urlencode({k: v for k, v in merged.items() if v not in (None, "")})


def card_icons(yellow: int, red: int) -> str:
    """Small card icons: yellow, red, or one card split yellow/red when a match had both."""
    yellow = 0 if pd.isna(yellow) else int(yellow)
    red = 0 if pd.isna(red) else int(red)
    if not yellow and not red:
        return ""
    words = [f"{n} {colour} card{'s' if n > 1 else ''}" for n, colour in ((yellow, "yellow"), (red, "red")) if n]
    tip = html.escape(" and ".join(words))
    if yellow and red:
        icon = "<span class='rcard yr'></span>"
        extra = f"<small>{yellow}+{red}</small>" if yellow + red > 2 else ""
    else:
        icon = f"<span class='rcard {'y' if yellow else 'r'}'></span>"
        n = yellow or red
        extra = f"<small>×{n}</small>" if n > 1 else ""
    return f"<span class='cards' title='{tip}'>{icon}{extra}</span>"


def cards_kpi(col, yellow: int, red: int, help_text: str = "") -> None:
    """A KPI card in the same style as st.metric, with card icons instead of a number."""
    tip = f" title='{html.escape(help_text)}'" if help_text else ""
    col.markdown(
        f"<div class='kpi-cards'{tip}><div class='lbl'>Cards</div><div class='val'>"
        f"<span><span class='rcard y'></span>{int(yellow)}</span>"
        f"<span><span class='rcard r'></span>{int(red)}</span></div></div>",
        unsafe_allow_html=True,
    )


# --------------------------------------------------------------------------- navigation

def go_to_team(team_id: str) -> None:
    st.query_params["team"] = str(team_id)
    st.rerun()


def back_to_main() -> None:
    st.query_params.pop("team", None)
    st.rerun()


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
        medals[["team_name", "golds", "silvers", "bronzes", "team_id"]], link=("team_id", "team_name"),
        column_config={"team_name": "Team", "golds": "🥇 1st", "silvers": "🥈 2nd", "bronzes": "🥉 3rd"},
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
    st.caption("Click a team to open its page.")
    table(
        view, left=2, link=("team_id", "team_name"),
        column_config={
            "team_name": "Team", "series_points_earned": "Series pts",
            "won": "Won", "lost": "Lost", "points_for": "PF", "points_against": "PA",
            "point_diff": st.column_config.NumberColumn("PD", format="%+d"),
        },
    )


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
    st.caption("Click a team to open its page.")
    table(
        view, left=2, link=("team_id", "team_name"),
        column_config={
            "series_position": "Pos", "team_name": "Team", "series_points": "Series pts",
            "played": "Played", "won": "Won", "lost": "Lost",
            "points_for": "PF", "points_against": "PA",
            "point_diff": st.column_config.NumberColumn("PD", format="%+d"),
        },
    )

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
    layers.append(alt.Chart(mine).mark_line(color=colour, strokeWidth=4).encode(x=x, y=y, tooltip=tooltip))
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
        dy=-20, fontWeight="bold", fontSize=13, color="#111827").encode(x=x, y=y, text="Series points:Q", tooltip=tooltip))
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
    # Kept in the URL so they survive the reload that a column sort triggers.
    team_names = sorted(p["team_name"].unique())
    search = c1.text_input("Search players", value=st.query_params.get("q", ""), placeholder="Name...")
    picked = c2.multiselect("Teams", team_names, default=[t for t in st.query_params.get("teams", "").split(",")
                                                          if t in team_names])
    min_points = c3.number_input("Min points", min_value=0, step=5,
                                 value=int(st.query_params.get("min", 0) or 0))
    st.query_params.update({"q": search, "teams": ",".join(picked), "min": str(min_points)})

    if search:
        p = p[p["player_name"].str.contains(search, case=False, na=False)]
    if picked:
        p = p[p["team_name"].isin(picked)]
    p = p[p["points"] >= min_points].sort_values(["points", "tries"], ascending=False)

    scorers_chart(p, key=f"{comp}-{gender}-{leg}", title="Top 10" + where, colour=NEUTRAL)

    view = p[["player_name", "team_name", "position", "matches", "starts",
              "points", "tries", "conversions", "conversion_rate", "team_id", "player_id"]]
    st.caption("Click a column header to sort by it (click again to flip). Click a player or team to open their page.")
    table(
        view, left=2, link=("team_id", "team_name"), player_link=True, sort_key="leaders", max_height=560,
        column_config={
            "player_name": "Player", "team_name": "Team", "position": "Position",
            "matches": st.column_config.NumberColumn("Matches", help="Named in the matchday 12 (starter or replacement)"),
            "starts": st.column_config.NumberColumn("Starts", help="Named in the starting 7"),
            "points": "Points", "tries": "Tries", "conversions": "Conversions",
            "conversion_rate": st.column_config.ProgressColumn("Conversion %", min_value=0, max_value=1),
        },
    )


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
    # No attempts means no rate, not 0%.
    top["conv_text"] = (top["conv_pct"] * 100).round().astype(int).astype(str).add("%").where(attempts > 0, "N/A")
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
               alt.Tooltip("conv_text:N", title="Conversion %")]
    # Every layer gets its own click selection, so a click on the bar, the total or the badge
    # opens the player page.
    picks = [alt.selection_point(fields=["player_id"], name=f"pick{i}") for i in range(4)]
    bars = alt.Chart(top).mark_bar(cornerRadiusEnd=4, strokeWidth=1, cursor="pointer").encode(
        x=x, y=y, color=alt.Color("colour:N", scale=None), stroke=alt.Stroke("outline:N", scale=None),
        tooltip=tooltip).add_params(picks[0])
    totals = alt.Chart(top).mark_text(align="left", dx=6, fontWeight="bold", fontSize=12, cursor="pointer").encode(
        x=x, y=y, text="label:N", tooltip=tooltip).add_params(picks[1])
    with_logo = top[top["logo"].notna()]
    without = top[top["logo"].isna()]
    badge_text = alt.Chart(without).mark_text(align="left", dx=6, fontWeight="bold", fontSize=11,
                                              cursor="pointer").encode(
        x=alt.datum(0), y=y, text="abbreviation:N", color=alt.Color("text_colour:N", scale=None),
        tooltip=tooltip).add_params(picks[2])
    logos = alt.Chart(with_logo).mark_image(width=20, height=20, align="left", cursor="pointer").encode(
        x=alt.datum(0), y=y, url="logo:N", tooltip=tooltip).add_params(picks[3])
    layers = [bars, totals, badge_text, logos] if badges else [bars, totals]
    chart = alt.layer(*layers).properties(height=alt.Step(30)).configure_view(stroke=None)
    chart_key = f"scorers-{key}-{metric}"

    def open_player() -> None:
        state = st.session_state.get(chart_key)
        selection = state.selection if state else {}
        for name in ("pick0", "pick1", "pick2", "pick3"):
            picked = selection.get(name) or []
            if picked and picked[0].get("player_id"):
                st.query_params["player"] = str(picked[0]["player_id"])
                return

    st.altair_chart(chart, width="stretch", on_select=open_player, key=chart_key)
    st.caption("Click a bar to open the player's page.")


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
    name = teams["short_name"].map(lambda n: html.escape(str(n)))
    tm = data["fact_team_match"].set_index(["match_id", "team_id"])[["yellow_cards", "red_cards"]]

    def with_cards(match_ids: pd.Series, team_ids: pd.Series) -> list[str]:
        out = []
        for mid, tid in zip(match_ids, team_ids):
            c = tm.loc[(mid, tid)] if (mid, tid) in tm.index else None
            out.append(name.get(tid, "") + (card_icons(c["yellow_cards"], c["red_cards"]) if c is not None else ""))
        return out

    view = pd.DataFrame({
        "Match": m["match_number"],
        "Phase": m["phase"],
        "Team A": with_cards(m["match_id"], m["team_a_id"]),
        "Score": m["score_a"].astype(str) + " - " + m["score_b"].astype(str),
        "Team B": with_cards(m["match_id"], m["team_b_id"]),
    })
    table(view, left=0, html_cols=("Team A", "Team B"))
    st.caption("Card icons show yellow and red cards; a split card means both in the same match.")


REPO = "jeffreyrein9/hsbc_sevens_dashboard"


@st.cache_data(ttl=1800, show_spinner=False)
def last_refresh_run() -> pd.Timestamp | None:
    """When the daily refresh workflow last succeeded (GitHub's public API), or None if unreachable."""
    try:
        r = requests.get(f"https://api.github.com/repos/{REPO}/actions/workflows/refresh.yml/runs",
                         params={"status": "success", "per_page": 1}, timeout=4)
        r.raise_for_status()
        runs = r.json().get("workflow_runs", [])
        return pd.Timestamp(runs[0]["updated_at"]) if runs else None
    except Exception:  # noqa: BLE001 - the line just falls back to the data timestamp
        return None


def freshness_line() -> str:
    """'Last refreshed ... · latest tournament ...' under the title."""
    parts = []
    run = last_refresh_run()
    if run is not None:
        parts.append(f"🔄 Last refreshed {run:%b %-d, %H:%M} UTC")
    else:
        changed = data["ingest_log"]["changed_at"].max() if not data["ingest_log"].empty else None
        if changed:
            parts.append(f"🔄 Last refreshed {pd.Timestamp(changed):%b %-d, %Y}")
    played = data["events"][data["events"]["event_id"].isin(data["mart_finishes"]["event_id"])]
    if not played.empty:
        latest = played.sort_values("end_date").iloc[-1]
        start, end = pd.Timestamp(latest["start_date"]), pd.Timestamp(latest["end_date"])
        parts.append(f"latest tournament: {latest['city']} ({start:%b %-d}–{end:%-d})")
    return " · ".join(parts)


def main_page() -> None:
    st.title("🏉 HSBC SVNS Dashboard")
    st.caption("Standings, point leaders, team and player pages for the 2026/27 HSBC SVNS series.")
    st.markdown(f"<p class='updated'>{freshness_line()}</p>", unsafe_allow_html=True)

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

def team_theme(team_id: str) -> str:
    """Banner gradient, readable banner text and team-coloured pickers. Returns the chart accent colour."""
    primary, secondary, _ = team_style(teams.loc[team_id])
    accent = team_colour(team_id)  # drawable on white (Fiji's white primary falls back to black)
    hero_text = "#111827" if is_light(primary) else "#FFFFFF"
    st.markdown(
        f"<style>.team-hero {{background: linear-gradient(120deg, {primary} 0%, {secondary} 100%);}}"
        f".team-hero h1, .team-hero p {{color: {hero_text} !important;}}"
        f"[data-testid='stButtonGroup'] button[aria-checked='true'] "
        f"{{background: {accent}1A !important; border-color: {accent} !important; "
        f"color: {secondary if is_light(accent) else accent} !important;}}</style>",
        unsafe_allow_html=True,
    )
    return accent


def team_page(team_id: str) -> None:
    if team_id not in teams.index:
        st.error("Team not found.")
        if st.button("← Back to dashboard"):
            back_to_main()
        return
    team = teams.loc[team_id]
    primary, secondary, logo = team_style(team)
    gender_label = "Men's" if team["gender"] == "men" else "Women's"

    accent = team_theme(team_id)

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
    k = st.columns(7)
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
    cards_kpi(k[6], tm["yellow_cards"].sum(), tm["red_cards"].sum(), "Yellow and red cards shown to the team")


def tournament_matches(team_id: str, event_id: str) -> None:
    tm = data["fact_team_match"]
    tm = tm[(tm["team_id"] == team_id) & (tm["event_id"] == event_id)].sort_values("kickoff_utc")
    table(
        pd.DataFrame({
            "Phase": tm["phase"],
            "Opponent": tm["opponent_id"].map(teams["short_name"]),
            "Result": tm["result"] + [card_icons(y, r) for y, r in zip(tm["yellow_cards"], tm["red_cards"])],
            "Score": tm["points_for"].astype(str) + " - " + tm["points_against"].astype(str),
            "Tries": tm["tries_for"].astype(str) + " - " + tm["tries_against"].astype(str),
        }),
        left=2, html_cols=("Result",),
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
                 "conversion_rate", "player_id"]],
        left=2, player_link=True,
        column_config={
            "player_name": "Player", "position": "Position",
            "matches": st.column_config.NumberColumn(
                "Matches", help="Named in the matchday 12 (starter or replacement). The API doesn't say "
                                "whether a replacement came on."),
            "starts": st.column_config.NumberColumn("Starts", help="Named in the starting 7"),
            "points": "Points", "tries": "Tries", "conversions": "Conversions",
            "conversion_rate": st.column_config.ProgressColumn("Conversion %", min_value=0, max_value=1,
                                                               color=colour),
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
    st.caption("Click a team to open its page.")
    table(
        view, left=1, link=("opponent_id", "opponent_name"),
        column_config={
            "opponent_name": "Opponent", "played": "Played", "won": "Won", "lost": "Lost",
            "points_for": "PF", "points_against": "PA",
            "point_diff": st.column_config.NumberColumn("PD", format="%+d"),
        },
    )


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


def back_from_player() -> None:
    st.query_params.pop("player", None)
    st.rerun()


def player_page(player_id: str) -> None:
    players = data["dim_player"].set_index("player_id")
    if player_id not in players.index:
        st.error("Player not found.")
        if st.button("← Back"):
            back_from_player()
        return
    player = players.loc[player_id]
    team_id = str(player["team_id"])
    team = teams.loc[team_id] if team_id in teams.index else None
    accent = team_theme(team_id) if team is not None else "#C8102E"
    flag = team_style(team)[2] if team is not None else ""

    back_label = f"← Back to {team['short_name']}" if st.query_params.get("team") and team is not None \
        else "← Back"
    if st.button(back_label):
        back_from_player()

    log = data["fact_player_match"]
    log = log[(log["player_id"] == player_id) & log["is_in_matchday_squad"].astype(bool)]
    gender_label = "Men's" if player["gender"] == "men" else "Women's"
    comp = log["competition"].iloc[0] if not log.empty else "SVNS"
    bio = [b for b in (
        f"{int(player['height_cm'])} cm" if pd.notna(player.get("height_cm")) else "",
        f"born {player['birth_date']}" if pd.notna(player.get("birth_date")) else "",
    ) if b]
    team_link = (f"<a href='{url_with(team=team_id, player='')}' target='_self' style='color:inherit'>"
                 f"{html.escape(str(player['team_name']))}</a>")
    st.markdown(
        f"<div class='team-hero'><h1>{html.escape(str(player['player_name']))}</h1>"
        f"<p>{team_link} · {html.escape(str(player['position']))} · {gender_label} {comp}"
        f"{' · ' + ' · '.join(bio) if bio else ''}</p>{flag}</div>",
        unsafe_allow_html=True,
    )
    if log.empty:
        st.info("No matches in a matchday squad yet.")
        return

    # Season or one tournament, like the team page; filters the KPIs and the match log.
    by_event = log.groupby(["event_id", "event_city"], as_index=False).agg(
        kickoff=("kickoff_utc", "min"), points=("points", "sum"), tries=("tries", "sum"),
        conversions=("conversions", "sum"), matches=("match_id", "count")).sort_values("kickoff")
    order = list(by_event["event_city"])
    pick_key = f"tournament-player-{player_id}"
    if st.session_state.get(pick_key) not in ["Season", *order]:
        st.session_state[pick_key] = "Season"
    st.segmented_control("Show", ["Season", *order], key=pick_key,
                         help="Pick a tournament, or click its bar in the chart.")
    choice = st.session_state.get(pick_key) or "Season"
    shown = log if choice == "Season" else log[log["event_city"] == choice]
    where = "" if choice == "Season" else f" at {choice}"

    attempts = int(shown["conversions"].sum() + shown["missed_conversions"].sum())
    k = st.columns(7)
    k[0].metric("Matches", len(shown), help="Named in the matchday 12 (starter or replacement)")
    k[1].metric("Starts", int(shown["is_starter"].astype(bool).sum()))
    k[2].metric("Points", int(shown["points"].sum()))
    k[3].metric("Tries", int(shown["tries"].sum()))
    k[4].metric("Conversions", int(shown["conversions"].sum()))
    k[5].metric("Conversion %", f"{shown['conversions'].sum() / attempts:.0%}" if attempts else "N/A")
    cards_kpi(k[6], shown["yellow_cards"].sum(), shown["red_cards"].sum(), "Yellow and red cards shown to the player")

    # Points per tournament, in the team's colour; the picked tournament stays bright.
    by_event["label"] = by_event["points"].astype(str) + " pts · " + by_event["tries"].astype(str) + " tries"
    by_event["is_picked"] = (by_event["event_city"] == choice) | (choice == "Season")
    x = alt.X("event_city:N", sort=order, title=None, axis=alt.Axis(labelAngle=0, labelFontSize=13))
    y = alt.Y("points:Q", title=None, axis=None,
              scale=alt.Scale(domain=[0, max(10, by_event["points"].max() * 1.25)]))
    event_tooltip = [alt.Tooltip("event_city:N", title="Tournament"), alt.Tooltip("matches:Q", title="Matches"),
                     alt.Tooltip("points:Q", title="Points"), alt.Tooltip("tries:Q", title="Tries"),
                     alt.Tooltip("conversions:Q", title="Conversions")]
    bar_pick = alt.selection_point(fields=["event_city"], name="bar")
    bars = alt.Chart(by_event).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, color=accent,
                                        size=70, cursor="pointer").encode(
        x=x, y=y, tooltip=event_tooltip,
        opacity=alt.condition("datum.is_picked", alt.value(1), alt.value(0.3))).add_params(bar_pick)
    labels = alt.Chart(by_event).mark_text(dy=-10, fontWeight="bold", fontSize=13, color="#111827").encode(
        x=x, y=y, text="label:N", tooltip=event_tooltip)
    chart_key = f"player-bars-{player_id}"

    def on_bar_click() -> None:
        state = st.session_state.get(chart_key)
        picked = (state.selection.get("bar") or []) if state else []
        city = picked[0].get("event_city") if picked else None
        if city:
            st.session_state[pick_key] = city

    st.subheader("Points by tournament")
    st.altair_chart((bars + labels).properties(height=220).configure_view(stroke=None)
                    .configure_axis(grid=False, domain=False, ticks=False), width="stretch",
                    on_select=on_bar_click, key=chart_key)

    # Match log, with card icons next to the result.
    tm = data["fact_team_match"].set_index(["match_id", "team_id"])
    rows = []
    for r in shown.sort_values("kickoff_utc").itertuples():
        m = tm.loc[(r.match_id, r.team_id)] if (r.match_id, r.team_id) in tm.index else None
        result = f"{m['result']} {m['points_for']}-{m['points_against']}" if m is not None else ""
        rows.append({
            "Tournament": r.event_city, "Phase": r.phase,
            "opponent_name": teams["short_name"].get(m["opponent_id"], "") if m is not None else "",
            "opponent_id": m["opponent_id"] if m is not None else None,
            "Result": html.escape(result) + card_icons(r.yellow_cards, r.red_cards),
            "Role": r.squad_role, "Points": r.points, "Tries": r.tries, "Conversions": r.conversions,
        })
    st.subheader(f"Match log{where}")
    st.caption("Click an opponent to open their page. Card icons next to a result are the player's "
               "yellow or red cards in that match.")
    table(pd.DataFrame(rows), left=3, link=("opponent_id", "opponent_name"),
          column_config={"opponent_name": "Opponent"}, html_cols=("Result",))


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


# --------------------------------------------------------------------------- entry

player_param = st.query_params.get("player")
team_param = st.query_params.get("team")
if player_param:
    player_page(str(player_param))
elif team_param:
    team_page(str(team_param))
else:
    main_page()

st.markdown(
    "<p class='footnote'>Data: World Rugby's public API behind svns.com, refreshed daily. "
    "An independent portfolio project, not affiliated with World Rugby or HSBC. "
    "Team names and emblems belong to their national unions.</p>",
    unsafe_allow_html=True,
)
