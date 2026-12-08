"""The Home court screen: what playing at home is worth, and is the edge fading?

Spec.md questions 4 and 5. Shown for the full range of seasons; the season
range slider is a separate Issue (#26).
"""

import streamlit as st

from dashboard import charts, db, metrics

LATEST_SEASON = 2022  # 2022-23, the most recent complete season
FIRST_SEASON = 1985  # 1985-86

st.title("Home court")


# Cached for ten minutes: every viewer shares one answer.
@st.cache_data(ttl=600)
def load_home_win_share():
    return metrics.home_win_share(db.get_engine(), FIRST_SEASON, LATEST_SEASON)


@st.cache_data(ttl=600)
def load_home_margin():
    return metrics.home_margin(db.get_engine(), LATEST_SEASON)


@st.cache_data(ttl=600)
def load_margin_ten_seasons():
    """Home margin over the ten seasons 2013-14 to 2022-23, regular season."""
    comparison = metrics.playoff_comparison(db.get_engine(), LATEST_SEASON - 9, LATEST_SEASON)
    return comparison.loc[comparison["season_type"] == "Regular Season", "home_margin"].iloc[0]


trend = load_home_win_share()
margin = load_home_margin()
if trend.dropna(subset=["home_win_share"]).empty or margin.empty:
    charts.nothing_to_show("home court")
    st.stop()

played = trend.dropna(subset=["home_win_share"])
first, latest = played.iloc[0], played.iloc[-1]
games = int(margin.loc[0, "games"])
home_margin = margin.loc[0, "home_margin"]
ten_season_margin = load_margin_ten_seasons()

latest_share = charts.fmt(latest["home_win_share"], "percent")
first_share = charts.fmt(first["home_win_share"], "percent")
points = charts.fmt(home_margin, "decimal")
direction = "shrunk" if latest["home_win_share"] < first["home_win_share"] else "grown"

charts.headline(
    f"Home teams won {latest_share} of games in {latest['season']}, "
    f"down from {first_share} in {first['season']}; home is worth {points} points."
    if direction == "shrunk" else
    f"Home teams won {latest_share} of games in {latest['season']}, "
    f"up from {first_share} in {first['season']}; home is worth {points} points."
)

charts.kpi_row([
    {
        "label": "Home win share", "value": latest["home_win_share"], "kind": "percent",
        "comparison": f"vs {first_share} in {first['season']}",
    },
    {
        "label": "Home margin", "value": home_margin, "kind": "decimal",
        "comparison": f"vs {charts.fmt(ten_season_margin, 'decimal')}, 10-season average",
    },
])
st.caption("Home margin is in points.")

charts.headline(
    f"The home edge has {direction} from {first_share} to {latest_share}",
    "games won by the home team / all games, by season",
)
fig = charts.trend_line(trend, "season", "home_win_share", kind="percent")
charts.show(charts.mark_unusual_seasons(fig, trend, "season", "home_win_share"))

charts.headline(
    f"Playing at home was worth {points} points in {latest['season']}",
    f"average home points minus road points, {games:,} games",
)
