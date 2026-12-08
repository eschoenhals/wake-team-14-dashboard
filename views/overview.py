"""The Overview screen: the headline answer for each of the four areas.

Spec.md question 11. No filters. The four tiles carry equal weight; only the
chart highlights the area that has changed the most.
"""

import pandas as pd
import streamlit as st

from dashboard import charts, db, metrics

st.title("Overview")


# Cached for ten minutes: every viewer shares one answer.
@st.cache_data(ttl=600)
def load_change():
    return metrics.change_since_1985(db.get_engine())


@st.cache_data(ttl=600)
def load_referee_gaps():
    return metrics.referee_gaps(db.get_engine())


change = load_change()
gaps = load_referee_gaps()
if change.empty or gaps.empty:
    charts.nothing_to_show("the overview")
    st.stop()

areas = change.set_index("area")
fouls_gap = gaps.set_index("measure").loc["fouls"]
first_season, last_season = "1985-86", "2022-23"

# The area that has changed most, whichever way it moved.
lead = areas["change"].abs().idxmax()
lead_change = charts.fmt(areas.loc[lead, "change"], "change")
others = areas.drop(lead)["change"].sort_values(ascending=False)

if lead == "Three-point share":
    takeaway = (
        "The three-pointer has changed the game most: its share of shots is "
        f"{'up' if areas.loc[lead, 'change'] > 0 else 'down'} "
        f"{charts.fmt(abs(areas.loc[lead, 'change']), 'change').lstrip('+')} since {first_season}."
    )
else:
    takeaway = f"{lead} has changed most since {first_season}: {lead_change}."
charts.headline(takeaway)


def then(area: str, kind: str) -> str:
    return f"vs {charts.fmt(areas.loc[area, 'first_value'], kind)} in {first_season}"


charts.kpi_row([
    {
        "label": "Three-pointer", "value": areas.loc["Three-point share", "last_value"],
        "kind": "percent", "comparison": then("Three-point share", "percent"),
    },
    {
        "label": "Home court", "value": areas.loc["Home win share", "last_value"],
        "kind": "percent", "comparison": then("Home win share", "percent"),
    },
    {
        "label": "Rest", "value": areas.loc["Back-to-backs per team", "last_value"],
        "kind": "decimal", "comparison": then("Back-to-backs per team", "decimal"),
    },
    {
        "label": "Referees", "value": fouls_gap["gap"], "kind": "decimal2",
        "comparison": f"vs {charts.fmt(fouls_gap['luck_gap'], 'decimal2')} luck",
    },
])
st.caption(
    f"Regular season. Three-pointer, Home court and Rest: {last_season}; Referees: "
    f"2018-19 to {last_season}. Three-pointer: share of shots that are threes. Home court: share of "
    "games the home team won. Rest: back-to-backs per team per 82 games. Referees: "
    "gap between referees in fouls per game, beside what luck alone would give."
)

charts.headline(
    f"{lead} changed most ({lead_change}); the other three areas changed "
    f"{charts.fmt(others.iloc[0], 'change')} to {charts.fmt(others.iloc[-1], 'change')}",
    f"Change from {first_season} to {last_season}, regular season",
)
bars = pd.DataFrame({"area": areas.index, "change": areas["change"].to_numpy()})
charts.show(charts.ranked_bar(bars, "area", "change", kind="change", highlight=lead))
