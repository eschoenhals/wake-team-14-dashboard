"""The Playoffs screen: how do the playoffs differ? (spec.md question 12)

No filters: ten seasons, 2013-14 to 2022-23, with the playoffs set beside the
regular season and never added to it.
"""

import pandas as pd
import streamlit as st

from dashboard import charts, db, metrics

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

# The table's rows, in the drawing's order: (label, column, number kind).
MEASURES = [
    ("Three-point share", "three_point_share", "percent"),
    ("More-threes win share", "more_threes_win_share", "percent"),
    ("Better-shooting win share", "better_shooting_win_share", "percent"),
    ("Home win share", "home_win_share", "percent"),
    ("Home margin", "home_margin", "decimal"),
    ("Fouls per game", "fouls_per_game", "decimal"),
    ("Total points per game", "points_per_game", "decimal"),
]

def cell(row, column: str, kind: str) -> str:
    """One table value as text; the home margin carries its unit."""
    unit = " pts" if column == "home_margin" else ""
    return charts.fmt(row[column], kind) + unit


# Written as text because one column holds both percentages and plain numbers.
table = pd.DataFrame(
    [
        {
            "Measure": label,
            "Regular season": cell(regular, column, kind),
            "Playoffs": cell(playoffs, column, kind),
        }
        for label, column, kind in MEASURES
    ]
)
st.dataframe(table, hide_index=True, width="stretch")
