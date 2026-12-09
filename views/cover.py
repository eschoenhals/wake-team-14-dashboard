"""The cover: where the app opens (Make it yours).

The database's name, the main takeaway and the chart that shows it, the
headline numbers running from 1985-86 to today (sample 1), and the
commissioner's brief, word for word. It replaced the Overview screen.
"""

from pathlib import Path

import pandas as pd
import streamlit as st

from dashboard import animations, charts, db, metrics

BRIEF = Path(__file__).resolve().parent.parent / "briefs" / "stakeholder-email.md"
FIRST_SEASON, LAST_SEASON = "1985-86", "2022-23"
LATEST_YEAR = int(LAST_SEASON[:4])  # the queries name a season by the year it starts


# Cached for ten minutes: every viewer shares one answer.
@st.cache_data(ttl=600)
def load_about():
    return metrics.about(db.get_engine())


@st.cache_data(ttl=600)
def load_opening():
    engine = db.get_engine()
    cost = metrics.back_to_back_cost(engine, LATEST_YEAR).set_index("venue")
    return {
        "trends": animations.trends(engine),
        "referees": animations.referees(engine),
        "road_cost": float(cost.loc["road", "cost"]),
    }


@st.cache_data(ttl=600)
def load_change():
    return metrics.change_since_1985(db.get_engine())


about = load_about()
st.title(about.loc[0, "display_name"])
st.caption(about.loc[0, "description"])

change = load_change()
if change.empty:
    charts.nothing_to_show("the cover")
    st.stop()
areas = change.set_index("area")

# The area that has changed most, whichever way it moved.
lead = areas["change"].abs().idxmax()
lead_change = charts.fmt(areas.loc[lead, "change"], "change")
others = areas.drop(lead)["change"].sort_values(ascending=False)

if lead == "Three-point share":
    moved = "up" if areas.loc[lead, "change"] > 0 else "down"
    takeaway = (
        "The three-pointer has changed the game most: its share of shots is "
        f"{moved} {charts.fmt(abs(areas.loc[lead, 'change']), 'change').lstrip('+')} since {FIRST_SEASON}."
    )
else:
    takeaway = f"{lead} has changed most since {FIRST_SEASON}: {lead_change}."
charts.headline(takeaway)

st.iframe(animations.page("tiles.html", load_opening()), height="content")

charts.headline(
    f"{lead} changed most ({lead_change}); the other three areas changed "
    f"{charts.fmt(others.iloc[0], 'change')} to {charts.fmt(others.iloc[-1], 'change')}",
    f"change from {FIRST_SEASON} to {LAST_SEASON}, regular season",
)
bars = pd.DataFrame({"area": areas.index, "change": areas["change"].to_numpy()})
charts.show(charts.ranked_bar(bars, "area", "change", kind="change", highlight=lead, by_size=True))

st.subheader("The brief")
# Our own file, shown exactly as written; the header lines carry line breaks.
st.markdown(BRIEF.read_text(encoding="utf-8").strip(), unsafe_allow_html=True)
