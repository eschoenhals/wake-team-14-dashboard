"""The cover page (Issue #29, Make it yours): the first thing a new visitor sees.

It carries the database's name and the stakeholder's brief, word for word.
"""

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from dashboard import metrics

ROOT = Path(__file__).resolve().parent.parent
BRIEF = (ROOT / "briefs" / "stakeholder-email.md").read_text(encoding="utf-8").strip()


@pytest.fixture(scope="module")
def new_visit(engine):
    """The whole app, opened the way a new visitor opens it."""
    st.secrets._reset()
    app = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=90).run()
    assert not app.exception
    assert not app.error
    yield app
    # Streamlit keeps each cached answer for the whole test run; clear ours so
    # the connection tests that follow still reach the password check.
    st.cache_data.clear()


def test_app_opens_on_the_cover_with_the_database_name(new_visit, engine):
    name = metrics.about(engine).loc[0, "display_name"]
    assert [t.value for t in new_visit.title] == [name]
    assert new_visit.get("iframe"), "the opening animation is not on the page"


def test_cover_shows_the_stakeholder_brief_word_for_word(new_visit):
    shown = [m.value.strip() for m in new_visit.markdown]
    assert BRIEF in shown, "the brief is not on the cover exactly as written"


# The bar chart that shows the takeaway, moved here from the Overview screen
# (AC-15 in spec.md): the change in each area since 1985-86, and the highlight.
import base64  # noqa: E402
import json  # noqa: E402

import numpy as np  # noqa: E402

from dashboard import charts  # noqa: E402

TAKEAWAY = (
    "The three-pointer has changed the game most: its share of shots is up 931% since 1985-86."
)


def _values(array) -> list:
    """A list from one array in a chart's specification (plain, or packed as base64)."""
    if isinstance(array, dict) and "bdata" in array:
        packed = np.frombuffer(base64.b64decode(array["bdata"]), dtype=np.dtype(array["dtype"]))
        return [float(v) for v in packed]
    return list(array)


def test_cover_states_the_takeaway(new_visit):
    assert TAKEAWAY in [s.value for s in new_visit.subheader]


def test_ac15_cover_changes_and_highlight(new_visit):
    drawn = new_visit.get("plotly_chart")
    assert len(drawn) == 1, f"expected one chart, found {len(drawn)}"
    bar = json.loads(drawn[0].proto.spec)["data"][0]
    result = {
        area: (change, color)
        for area, change, color in zip(_values(bar["y"]), _values(bar["x"]), bar["marker"]["color"])
    }
    assert {area: round(change * 100) for area, (change, _) in result.items()} == {
        "Three-point share": 931,
        "Home win share": -11,
        "Fouls per game": -21,
        "Back-to-backs per team": -40,
    }
    assert list(result) == [  # ranked, largest change first
        "Three-point share", "Home win share", "Fouls per game", "Back-to-backs per team",
    ]
    colors = {area: color for area, (_, color) in result.items()}
    assert colors["Three-point share"] == charts.ACCENT  # only the three-pointer is highlighted
    assert {c for area, c in colors.items() if area != "Three-point share"} == {charts.NEUTRAL}
    assert bar["texttemplate"] == "%{x:+.0%}"  # written +931%, -11%
