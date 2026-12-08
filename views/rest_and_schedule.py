"""The Rest and schedule screen: what does a back-to-back cost, and how often is one played?

Spec.md questions 6 to 8. The season range slider changes the trend and the
words above it; the takeaway, tiles and bars stay on 2022-23.
"""

import streamlit as st

from dashboard import charts, db, metrics

LATEST_SEASON = 2022  # 2022-23, the most recent complete season
FIRST_SEASON = 1985  # 1985-86

st.title("Rest and schedule")


# Cached for ten minutes: every viewer shares one answer.
@st.cache_data(ttl=600)
def load_cost():
    return metrics.back_to_back_cost(db.get_engine(), LATEST_SEASON)


@st.cache_data(ttl=600)
def load_drops():
    return metrics.back_to_back_drops(db.get_engine(), LATEST_SEASON)


@st.cache_data(ttl=600)
def load_per_team(first_season, last_season):
    return metrics.back_to_backs_per_team(db.get_engine(), first_season, last_season)


def trend_title(on_file):
    """What the line shows over the chosen seasons: rose, fell, held, or one season."""
    first, last = on_file.iloc[0], on_file.iloc[-1]
    then = charts.fmt(first["back_to_backs_per_team"], "decimal")
    now = charts.fmt(last["back_to_backs_per_team"], "decimal")
    if len(on_file) == 1:
        return f"Back-to-backs were {now} per team in {last['season']}"
    if then == now:
        return f"Back-to-backs were {now} per team in both {first['season']} and {last['season']}"
    moved = "rose" if last["back_to_backs_per_team"] > first["back_to_backs_per_team"] else "fell"
    return f"Back-to-backs {moved} from {then} to {now} per team"


cost = load_cost()
drops = load_drops()
trend = load_per_team(FIRST_SEASON, LATEST_SEASON)  # all seasons: the takeaway and tiles
if cost.empty or drops.empty or trend.dropna(subset=["back_to_backs_per_team"]).empty:
    charts.nothing_to_show("rest and schedule")
    st.stop()

# The queries name the venue "road" / "home"; the charts label it "Road" / "Home".
cost = cost.assign(venue=cost["venue"].str.capitalize())
drops = drops.assign(venue=drops["venue"].str.capitalize())

# One row per venue, so each figure can be looked up by "Road" or "Home".
cost_by_venue = cost.set_index("venue")
drops_by_venue = drops.set_index("venue")

road_cost, home_cost = cost_by_venue.loc["Road", "cost"], cost_by_venue.loc["Home", "cost"]
road_games = int(cost_by_venue.loc["Road", "back_to_back_games"])
home_games = int(cost_by_venue.loc["Home", "back_to_back_games"])
road_shooting = drops_by_venue.loc["Road", "shooting_drop"]
road_scoring = drops_by_venue.loc["Road", "scoring_drop"]

played = trend.dropna(subset=["back_to_backs_per_team"])
first, latest = played.iloc[0], played.iloc[-1]

road_points = charts.fmt(road_cost, "decimal")
home_points = charts.fmt(home_cost, "decimal")
home_shooting = charts.fmt(drops_by_venue.loc["Home", "shooting_drop"], "decimal")
first_per_team = charts.fmt(first["back_to_backs_per_team"], "decimal")
fewer = latest["back_to_backs_per_team"] < first["back_to_backs_per_team"]


def venue_bars(df, value):
    """Road against home. Road takes the accent on all three bar charts, so it keeps one color."""
    charts.show(charts.ranked_bar(df, "venue", value, kind="decimal", highlight="Road"))


charts.headline(
    f"A back-to-back costs a road team {road_points} points and a home team {home_points}, "
    + ("and the league already plays fewer of them." if fewer
       else "and the league is not playing fewer of them.")
)

charts.kpi_row([
    {
        "label": "Road cost (points)", "value": road_cost, "kind": "decimal",
        "comparison": f"vs home {home_points}",
    },
    {
        "label": "Road shooting drop (pct points)", "value": road_shooting, "kind": "decimal",
        "comparison": f"vs home {home_shooting}",
    },
    {
        "label": "Back-to-backs per team (per 82 games)", "value": latest["back_to_backs_per_team"],
        "kind": "decimal", "comparison": f"vs {first_per_team} in {first['season']}",
    },
])

charts.headline(
    f"On the second night, road teams lose {road_points} points, home teams {home_points}",
    f"{latest['season']} regular season; rested minus back-to-back margin, in points; "
    "each team's first game of the season left out "
    f"({road_games:,} road, {home_games:,} home back-to-back games)",
)
venue_bars(cost, "cost")

# A drop below zero would mean teams did better on the second night.
slips = (drops[["shooting_drop", "scoring_drop"]] > 0).all().all()
charts.headline(
    f"On the second night, road teams shoot {charts.fmt(road_shooting, 'decimal')} "
    f"percentage points worse and score {charts.fmt(road_scoring, 'decimal')} fewer points" if slips
    else "Shooting and scoring do not both slip on the second night",
    f"{latest['season']} regular season; rested minus back-to-back, compared like for like "
    "(road with road); each team's first game of the season left out",
)
shooting_column, scoring_column = st.columns(2)
with shooting_column:
    st.markdown("**Shooting drop** (percentage points)")
    venue_bars(drops, "shooting_drop")
with scoring_column:
    st.markdown("**Scoring drop** (points)")
    venue_bars(drops, "scoring_drop")

# Question 8: back-to-backs season by season. The slider changes this part only.
seasons = trend["season"].tolist()
start, end = st.sidebar.select_slider(
    "Season range", options=seasons, value=(seasons[0], seasons[-1])
)
chosen = load_per_team(int(start[:4]), int(end[:4]))  # "2013-14" starts in 2013
on_file = chosen.dropna(subset=["back_to_backs_per_team"])

if on_file.empty:
    charts.nothing_to_show(start if start == end else f"{start} to {end}")
else:
    caption = (
        f"regular season, {start} to {end}; team games played the day after "
        "that team's previous game / all team games x 82, by season"
    )
    # Say so when the title's figures cover fewer seasons than were chosen.
    for season in chosen.loc[chosen["back_to_backs_per_team"].isna(), "season"]:
        caption += f"; {season} has no games on file"
    charts.headline(trend_title(on_file), caption)
    fig = charts.trend_line(chosen, "season", "back_to_backs_per_team", kind="decimal")
    charts.show(charts.mark_unusual_seasons(fig, chosen, "season", "back_to_backs_per_team"))
