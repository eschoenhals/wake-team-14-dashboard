"""Mockup of every screen, as drawn in design.md. Run with:  streamlit run mockup.py

Every number here is made up or pasted in from spec.md; this file never
connects to the database. Every headline, tile, and chart goes through
dashboard/charts.py, so the real app can reuse the same calls.
"""

import numpy as np
import pandas as pd
import streamlit as st

from dashboard import charts

st.set_page_config(page_title="League direction (mockup)", layout="wide")
st.warning("Mockup: made-up numbers")

SCREENS = ["Overview", "Three-pointer", "Home court", "Rest and schedule", "Referees", "Playoffs"]
YEARS = list(range(1985, 2023))
SEASONS = [f"{y}-{str(y + 1)[2:]}" for y in YEARS]


def _trend(start: float, end: float, curve: float, wiggle: float, seed: int) -> list[float]:
    """A plausible season series that starts and ends on the spec's figures."""
    rng = np.random.default_rng(seed)
    t = np.linspace(0, 1, len(YEARS))
    values = start + (end - start) * t**curve + rng.normal(0, wiggle, len(YEARS))
    values[0], values[-1] = start, end
    values[YEARS.index(2012)] = np.nan  # no regular-season games on file
    return list(values)


TREND = pd.DataFrame({
    "season": SEASONS,
    "three_share": _trend(0.038, 0.387, 1.7, 0.004, 1),
    "home_win": _trend(0.654, 0.580, 1.0, 0.008, 2),
    "back_to_backs": _trend(22.2, 13.4, 1.0, 0.7, 3),
})


def season_range() -> pd.DataFrame:
    """The sidebar slider, and the trend rows inside it."""
    first, last = st.sidebar.select_slider(
        "Season range", options=SEASONS, value=(SEASONS[0], SEASONS[-1])
    )
    low, high = SEASONS.index(first), SEASONS.index(last)
    return TREND.iloc[low : high + 1]


def screen(name: str, takeaway: str) -> None:
    st.title(name)
    charts.headline(takeaway)


def trend(df: pd.DataFrame, column: str, kind: str) -> None:
    if df[column].notna().sum() == 0:
        charts.nothing_to_show("this season range")
        return
    fig = charts.trend_line(df, "season", column, kind)
    charts.show(charts.mark_unusual_seasons(fig, df, "season", column))


def bars(rows: dict[str, float], kind: str, highlight: str | None = None) -> None:
    df = pd.DataFrame({"item": list(rows), "value": list(rows.values())})
    charts.show(charts.ranked_bar(df, "item", "value", kind=kind, highlight=highlight))


TREND_NOTE = (
    "Marked: 1998-99 and 2011-12 (shortened seasons), 2019-20 and 2020-21 (COVID). "
    "2012-13 has no regular-season games on file."
)

choice = st.sidebar.radio("Screens", SCREENS)

# ---------------------------------------------------------------- Overview
if choice == "Overview":
    screen(
        "Overview",
        "The three-pointer has changed the game most: its share of shots is up "
        "931% since 1985-86.",
    )
    charts.kpi_row([
        {"label": "Three-pointer: share of shots", "value": 0.387, "kind": "percent",
         "delta": 0.349, "versus": "vs 1985-86"},
        {"label": "Home court: home win share", "value": 0.580, "kind": "percent",
         "delta": -0.074, "versus": "vs 1985-86"},
        {"label": "Rest: back-to-backs per team", "value": 13.4, "kind": "decimal",
         "delta": -8.8, "versus": "vs 1985-86"},
        {"label": "Referees: fouls gap per game", "value": 0.90, "kind": "decimal2",
         "delta": 0.43, "versus": "vs luck alone"},
    ])
    charts.headline(
        "Three-point share changed most (+931%); the other three areas changed "
        "-11% to -40%",
        "Change from 1985-86 to 2022-23, regular season. Three-point share, home "
        "win share, back-to-backs per team, fouls per game.",
    )
    bars(
        {"Three-point share": 9.31, "Home win share": -0.11,
         "Fouls per game": -0.21, "Back-to-backs per team": -0.40},
        "percent", highlight="Three-point share",
    )

# ----------------------------------------------------------- Three-pointer
elif choice == "Three-pointer":
    data = season_range()
    screen(
        "Three-pointer",
        "Threes are now 38.7% of shots, up from 3.8%, and the team that shoots "
        "them better wins far more often.",
    )
    charts.kpi_row([
        {"label": "Share of shots from three", "value": 0.387, "kind": "percent",
         "delta": 0.349, "versus": "vs 1985-86"},
        {"label": "Win share, team taking more threes", "value": 0.519, "kind": "percent",
         "delta": 0.019, "versus": "vs a coin flip"},
        {"label": "Win share, team shooting threes better", "value": 0.707, "kind": "percent",
         "delta": 0.207, "versus": "vs a coin flip"},
    ])
    charts.headline(
        "Three-point share rose from 3.8% to 38.7%",
        "Threes attempted by both teams / all shots attempted, by season, regular "
        "season. " + TREND_NOTE,
    )
    trend(data, "three_share", "percent")
    charts.headline(
        "The better three-point shooter wins 70.7% of games; the team taking "
        "more threes wins 51.9%",
        "2022-23 regular season; games tied on the measure are left out "
        "(1,177 and 1,216 games).",
    )
    bars(
        {"Team shooting threes better": 0.707, "Team taking more threes": 0.519},
        "percent",
    )

# -------------------------------------------------------------- Home court
elif choice == "Home court":
    data = season_range()
    screen(
        "Home court",
        "Home teams won 58.0% of games in 2022-23, down from 65.4% in 1985-86; "
        "home is worth 2.5 points.",
    )
    charts.kpi_row([
        {"label": "Home win share", "value": 0.580, "kind": "percent",
         "delta": -0.074, "versus": "vs 1985-86"},
        {"label": "Home margin (points)", "value": 2.5, "kind": "decimal",
         "delta": 0.2, "versus": "vs 10-season average"},
    ])
    charts.headline(
        "The home edge has shrunk from 65.4% to 58.0%",
        "Games won by the home team / all games, by season, regular season. "
        + TREND_NOTE,
    )
    trend(data, "home_win", "percent")
    charts.headline(
        "Playing at home was worth 2.5 points in 2022-23",
        "Average of home points minus road points, 2022-23 regular season, "
        "1,230 games.",
    )

# ------------------------------------------------------ Rest and schedule
elif choice == "Rest and schedule":
    data = season_range()
    screen(
        "Rest and schedule",
        "A back-to-back costs a road team 3.2 points and a home team 1.1, and the "
        "league already plays fewer of them.",
    )
    charts.kpi_row([
        {"label": "Road cost of a back-to-back (points)", "value": 3.2, "kind": "decimal",
         "delta": 2.1, "versus": "vs home"},
        {"label": "Home cost of a back-to-back (points)", "value": 1.1, "kind": "decimal",
         "delta": -2.1, "versus": "vs road"},
        {"label": "Back-to-backs per team (per 82 games)", "value": 13.4, "kind": "decimal",
         "delta": -8.8, "versus": "vs 1985-86"},
    ])
    charts.headline(
        "On the second night, road teams lose 3.2 points, home teams 1.1",
        "2022-23 regular season; average margin when rested minus on the second "
        "night of a back-to-back (238 road and 163 home back-to-back games). "
        "First games of the season left out.",
    )
    bars({"Road": 3.2, "Home": 1.1}, "decimal", highlight="Road")
    charts.headline(
        "Shooting and scoring both slip on the second night",
        "2022-23 regular season; rested minus back-to-back, road compared with "
        "road and home with home.",
    )
    left, right = st.columns(2)
    with left:
        st.markdown("**Shooting drop** (percentage points)")
        bars({"Road": 0.9, "Home": 0.3}, "decimal", highlight="Road")
    with right:
        st.markdown("**Scoring drop** (points)")
        bars({"Road": 0.7, "Home": 0.9}, "decimal", highlight="Road")
    charts.headline(
        "Back-to-backs fell from 22.2 to 13.4 per team",
        "Team games played the day after the team's previous game / all team "
        "games x 82, by season, regular season. " + TREND_NOTE,
    )
    trend(data, "back_to_backs", "decimal")

# ---------------------------------------------------------------- Referees
elif choice == "Referees":
    screen(
        "Referees",
        "Referees differ more than luck alone in fouls called and home win share, "
        "and barely more in total points.",
    )
    charts.kpi_row([
        {"label": "Gap in fouls per game", "value": 0.90, "kind": "decimal2",
         "delta": 0.43, "versus": "vs luck alone"},
        {"label": "Gap in total points per game", "value": 1.48, "kind": "decimal2",
         "delta": 0.09, "versus": "vs luck alone"},
        {"label": "Gap in home win share (percentage points)", "value": 3.8,
         "kind": "decimal", "delta": 0.3, "versus": "vs luck alone"},
    ])
    charts.headline(
        "Referees differ by 0.90 fouls a game; luck alone would give 0.47",
        "2018-19 to 2022-23 regular seasons, 69 referees with at least 100 "
        "games listing three officials. No names shown.",
    )
    left, right = st.columns(2)
    with left:
        st.markdown("**Fouls per game**")
        bars({"Referees": 0.90, "Luck alone": 0.47}, "decimal2", highlight="Referees")
    with right:
        st.markdown("**Total points per game**")
        bars({"Referees": 1.48, "Luck alone": 1.39}, "decimal2", highlight="Referees")
    charts.headline(
        "Home win share differs by 3.8 points between referees; luck alone "
        "would give 3.5",
        "2018-19 to 2022-23 regular seasons; typical gap between referees in "
        "percentage points.",
    )
    bars({"Referees": 3.8, "Luck alone": 3.5}, "decimal", highlight="Referees")

# ---------------------------------------------------------------- Playoffs
else:
    screen(
        "Playoffs",
        "Playoff games are called tighter and favor the home team more than "
        "regular-season games.",
    )
    charts.kpi_row([
        {"label": "Home margin (points)", "value": 3.8, "kind": "decimal",
         "delta": 1.5, "versus": "vs regular season"},
        {"label": "Share of shots from three", "value": 0.361, "kind": "percent",
         "delta": 0.022, "versus": "vs regular season"},
        {"label": "Fouls per game", "value": 42.4, "kind": "decimal",
         "delta": 2.1, "versus": "vs regular season"},
        {"label": "Home win share", "value": 0.591, "kind": "percent",
         "delta": 0.018, "versus": "vs regular season"},
    ])
    charts.headline(
        "Home margin is 3.8 points in the playoffs, 2.3 in the regular season",
        "2013-14 to 2022-23: 11,979 regular-season and 838 playoff games; 168 of "
        "the playoff games are from the two COVID seasons.",
    )
    table = pd.DataFrame(
        {
            "Measure": [
                "Three-point share", "More-threes win share",
                "Better-shooting win share", "Home win share",
                "Home margin (points)", "Fouls per game", "Total points per game",
                "Games",
            ],
            "Regular season": [
                "33.9%", "50.8%", "70.7%", "57.3%", "2.3", "40.3", "215.0", "11,979",
            ],
            "Playoffs": [
                "36.1%", "51.9%", "72.7%", "59.1%", "3.8", "42.4", "210.7", "838",
            ],
        }
    )
    st.dataframe(table, hide_index=True, width="stretch")
