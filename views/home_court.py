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


def trend_title(on_file):
    """What the line shows over the chosen seasons: grown, shrunk, held, or one season."""
    first, last = on_file.iloc[0], on_file.iloc[-1]
    then = charts.fmt(first["home_win_share"], "percent")
    now = charts.fmt(last["home_win_share"], "percent")
    if len(on_file) == 1:
        return f"The home win share was {now} in {last['season']}"
    if then == now:
        return f"The home win share was {now} in both {first['season']} and {last['season']}"
    moved = "grown" if last["home_win_share"] > first["home_win_share"] else "shrunk"
    return f"The home edge has {moved} from {then} to {now}"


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
        "label": "Home margin", "value": home_margin, "kind": "decimal",
        "comparison": f"vs {charts.fmt(ten_season_margin, 'decimal')}, 10-season average",
    },
])
st.caption("Home margin is in points.")

# Question 5: the share season by season. The slider changes this part only.
seasons = trend["season"].tolist()
start, end = st.sidebar.select_slider(
    "Season range", options=seasons, value=(seasons[0], seasons[-1])
)
chosen = load_home_win_share(int(start[:4]), int(end[:4]))  # "2013-14" starts in 2013
on_file = chosen.dropna(subset=["home_win_share"])

if on_file.empty:
    charts.nothing_to_show(start if start == end else f"{start} to {end}")
else:
    caption = f"games won by the home team / all games, by season; {start} to {end}"
    # Say so when the title's figures cover fewer seasons than were chosen.
    for season in chosen.loc[chosen["home_win_share"].isna(), "season"]:
        caption += f"; {season} has no games on file"
    charts.headline(trend_title(on_file), caption)
    fig = charts.trend_line(chosen, "season", "home_win_share", kind="percent")
    charts.show(charts.mark_unusual_seasons(fig, chosen, "season", "home_win_share"))

charts.headline(
    f"Playing at home was worth {points} points in {latest['season']}",
    f"average home points minus road points, {games:,} games",
)
