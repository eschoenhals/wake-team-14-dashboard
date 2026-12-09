"""The Home court screen: what playing at home is worth, and is the edge fading?

Spec.md questions 4 and 5. The season range slider changes the trend and the
words above it; the takeaway, tiles and margin stay on 2022-23.
"""

import streamlit as st

from dashboard import charts, db, metrics

LATEST_SEASON = 2022  # 2022-23, the most recent complete season
FIRST_SEASON = 1985  # 1985-86

st.title("Home court")


# Cached for ten minutes: every viewer shares one answer.
@st.cache_data(ttl=600)
def load_home_win_share(first_season, last_season):
    return metrics.home_win_share(db.get_engine(), first_season, last_season)


@st.cache_data(ttl=600)
def load_home_margin():
    return metrics.home_margin(db.get_engine(), LATEST_SEASON)


@st.cache_data(ttl=600)
def load_margin_ten_seasons():
    """Home margin over the ten seasons 2013-14 to 2022-23, regular season."""
    comparison = metrics.playoff_comparison(db.get_engine(), LATEST_SEASON - 9, LATEST_SEASON)
    return comparison.loc[comparison["season_type"] == "Regular Season", "home_margin"].iloc[0]


def home_edge_moved(rose, then, now, last_season):
    """"Has grown" only for a range that reaches today; "grew" for one in the past."""
    if last_season.startswith(str(LATEST_SEASON)):
        verb = "has grown" if rose else "has shrunk"
    else:
        verb = "grew" if rose else "shrank"
    return f"The home edge {verb} from {then} to {now}"


trend = load_home_win_share(FIRST_SEASON, LATEST_SEASON)  # all seasons: the takeaway and tiles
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
        "label": "Home margin", "value": home_margin, "kind": "decimal", "unit": "points",
        "comparison": f"vs {charts.fmt(ten_season_margin, 'decimal')}, 10-season average",
    },
])

# Question 4: the share season by season. The slider changes this part only.
charts.season_range_trend(
    trend["season"].tolist(), load_home_win_share, "home_win_share", kind="percent",
    note="Games won by the home team / all games, by season; {seasons}, regular season",
    was=lambda figure: f"The home win share was {figure}",
    moved=home_edge_moved,
    floor=0.5,  # a coin flip: the line's height above it is the home edge
)

charts.headline(
    f"Playing at home was worth {points} points in {latest['season']}",
    f"Average home points minus road points; {latest['season']} regular season, {games:,} games",
)
