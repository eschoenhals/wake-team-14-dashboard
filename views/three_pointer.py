"""The Three-pointer screen (design.md § Three-pointer): questions 1, 2 and 3."""

import pandas as pd
import streamlit as st

from dashboard import animations, charts, db, metrics

st.title("Three-pointer")


@st.cache_data(ttl=600)
def load_share(first_season, last_season):
    return metrics.three_point_share(db.get_engine(), first_season, last_season)


@st.cache_data(ttl=600)
def load_more_threes():
    return metrics.more_threes_win_share(db.get_engine())


@st.cache_data(ttl=600)
def load_better_shooting():
    return metrics.better_shooting_win_share(db.get_engine())


def win_share_tile(label, result):
    """A win share against a coin flip: 50% is what no advantage would look like."""
    return {
        "label": label,
        "value": result["win_share"],
        "kind": "percent",
        "comparison": "vs 50% (coin flip)",
    }


share = load_share(1985, 2022)  # all seasons: the takeaway and tiles
more_result = load_more_threes()
better_result = load_better_shooting()
if share.dropna(subset=["three_point_share"]).empty or more_result.empty or better_result.empty:
    charts.nothing_to_show("the three-pointer")
    st.stop()

more, better = more_result.iloc[0], better_result.iloc[0]
first, latest = share.iloc[0], share.iloc[-1]
then = charts.fmt(first["three_point_share"], "percent")
now = charts.fmt(latest["three_point_share"], "percent")
more_wins = charts.fmt(more["win_share"], "percent")
better_wins = charts.fmt(better["win_share"], "percent")

charts.headline(
    f"Threes are now {now} of shots, up from {then}, "
    "and the team that shoots them better wins far more often."
)

charts.kpi_row([
    {
        "label": "Three-point share",
        "value": latest["three_point_share"],
        "kind": "percent",
        "comparison": f"vs {then} in {first['season']}",
    },
    win_share_tile("More-threes win share", more),
    win_share_tile("Better-shooting win share", better),
])

# Question 1: the share season by season. The slider changes this part only.
charts.season_range_trend(
    share["season"].tolist(), load_share, "three_point_share", kind="percent",
    note="Threes attempted / all shots, both teams, by season; {seasons}, regular season",
    was=lambda figure: f"Three-point share was {figure}",
    moved=lambda rose, then, now, _: (
        f"Three-point share {'rose' if rose else 'fell'} from {then} to {now}"
    ),
    slipped=lambda season, before: f" and slipped in {season} from {before} the season before",
)

# Questions 2 and 3: how often the team ahead on threes won the game.
charts.headline(
    f"The better three-point shooter wins {better_wins} of games; "
    f"the team taking more threes wins {more_wins}",
    f"Share of games won by the team ahead on each measure; {latest['season']} regular season; "
    f"{charts.fmt(more['games'], 'count')} games counted for more threes and "
    f"{charts.fmt(better['games'], 'count')} for better shooting (ties left out)",
)
leaders = pd.DataFrame({
    "team": ["Team shooting threes better", "Team taking more threes"],
    "win_share": [better["win_share"], more["win_share"]],
})
charts.show(charts.ranked_bar(leaders, "team", "win_share", kind="percent"))


# Make it yours: where the league shoots, season by season. Press Play.
# This story reads a prebuilt file from a second database, so it is not in the
# spec and its figures are not reconciled to the team's database.
@st.cache_data(ttl=600)
def load_shot_mountain():
    return animations.shot_mountain()


shots = load_shot_mountain()
# The season range slider above does not change this story, so the title says which seasons it covers.
seasons = shots["seasons"]
st.subheader(f"The shot mountain, in 3D ({seasons[0]['label']} to {seasons[-1]['label']})")
st.caption(
    "A column stands on every spot of the floor, as tall as the shots taken there. As the "
    "seasons play, the mid-range hills sink and a ridge rises along the three-point arc."
)
# The frame takes the page's own height, so nothing is cut off.
st.iframe(animations.page("shot_mountain.html", {"shots": shots}), height="content")
