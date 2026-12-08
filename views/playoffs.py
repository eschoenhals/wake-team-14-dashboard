"""The Playoffs screen: how do the playoffs differ? (spec.md question 12)

No filters: ten seasons, 2013-14 to 2022-23, with the playoffs set beside the
regular season and never added to it. In Make it yours the table gave way to
an animation of the same seven measures.
"""

import streamlit as st

from dashboard import animations, charts, db, metrics

st.title("Playoffs")


# Cached for ten minutes: every viewer shares one answer.
@st.cache_data(ttl=600)
def load_playoff_comparison():
    return metrics.playoff_comparison(db.get_engine())


comparison = load_playoff_comparison()
if len(comparison) < 2:  # both season types are needed to compare
    charts.nothing_to_show("the playoffs")
    st.stop()

by_type = comparison.set_index("season_type")
regular, playoffs = by_type.loc["Regular Season"], by_type.loc["Playoffs"]


def tile(label: str, column: str, kind: str) -> dict:
    """The playoff figure, with the regular season's written under it."""
    return {
        "label": label,
        "value": playoffs[column],
        "kind": kind,
        "comparison": f"vs {charts.fmt(regular[column], kind)}",
    }


charts.headline(
    "Playoff games are called tighter and favor the home team more than regular-season games."
)

charts.kpi_row([
    tile("Home margin", "home_margin", "decimal"),
    tile("Three-point share", "three_point_share", "percent"),
    tile("Fouls per game", "fouls_per_game", "decimal"),
    tile("Home win share", "home_win_share", "percent"),
])
st.caption("Each playoff figure against the regular season. Home margin is in points.")

charts.headline(
    f"Home margin is {charts.fmt(playoffs['home_margin'], 'decimal')} points in the playoffs, "
    f"{charts.fmt(regular['home_margin'], 'decimal')} in the regular season",
    "Home margin: average home points minus road points. "
    f"2013-14 to 2022-23; {charts.fmt(regular['games'], 'count')} regular-season and "
    f"{charts.fmt(playoffs['games'], 'count')} playoff games; "
    f"{charts.fmt(playoffs['covid_games'], 'count')} playoff games are from the two COVID seasons; "
    "win shares leave out games tied on the measure",
)

# Make it yours: the seven measures, sliding between the regular season and
# the playoffs, in place of the original table. Press Play.


@st.cache_data(ttl=600)
def load_playoff_animation():
    return animations.playoffs(db.get_engine())


st.iframe(animations.page("playoffs.html", {"playoffs": load_playoff_animation()}), height=500)
