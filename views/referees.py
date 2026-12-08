"""The Referees screen: does it matter who officiates? (spec.md questions 9 and 10)

No filters, and no referee is named or identified anywhere: the figures are
spreads across referees, never one referee's record.
"""

import pandas as pd
import streamlit as st

from dashboard import charts, db, metrics

st.title("Referees")


# Cached for ten minutes: every viewer shares one answer.
@st.cache_data(ttl=600)
def load_referee_gaps():
    return metrics.referee_gaps(db.get_engine())


gaps = load_referee_gaps()
if gaps.empty:
    charts.nothing_to_show("referees")
    st.stop()

by_measure = gaps.set_index("measure")
fouls, points, home = (by_measure.loc[m] for m in ("fouls", "points", "home_win_share"))
referees = int(fouls["referees"])


def versus(row, kind: str) -> str:
    return f"vs {charts.fmt(row['luck_gap'], kind)} luck"


def pair(row) -> pd.DataFrame:
    """The referees' gap beside the gap luck alone would give."""
    return pd.DataFrame({"who": ["Referees", "Luck alone"], "gap": [row["gap"], row["luck_gap"]]})


def small_bar(row, kind: str) -> None:
    charts.show(charts.ranked_bar(pair(row), "who", "gap", kind=kind, highlight="Referees"))


charts.headline(
    "Referees differ more than luck alone in fouls called and home win share, "
    "and barely more in total points."
)

charts.kpi_row([
    {"label": "Fouls gap", "value": fouls["gap"], "kind": "decimal2", "comparison": versus(fouls, "decimal2")},
    {"label": "Points gap", "value": points["gap"], "kind": "decimal2", "comparison": versus(points, "decimal2")},
    {"label": "Home win share gap", "value": home["gap"], "kind": "decimal", "comparison": versus(home, "decimal")},
])
st.caption("Fouls and points: per game. Home win share: percentage points.")

note = (
    "Typical gap between referees in each one's average difference from the season average; "
    f"2018-19 to 2022-23 regular season, {referees} referees with at least 100 three-official games, no names shown"
)

charts.headline(
    f"Referees differ by {charts.fmt(fouls['gap'], 'decimal2')} fouls a game; "
    f"luck alone would give {charts.fmt(fouls['luck_gap'], 'decimal2')}",
    note,
)
left, right = st.columns(2)
with left:
    st.markdown("**Fouls per game**")
    small_bar(fouls, "decimal2")
with right:
    st.markdown("**Total points**")
    small_bar(points, "decimal2")

charts.headline(
    f"Home win share differs by {charts.fmt(home['gap'], 'decimal')} percentage points between "
    f"referees; luck alone would give {charts.fmt(home['luck_gap'], 'decimal')}",
    note,
)
small_bar(home, "decimal")
