"""The Overview screen (Issue #24): what the reader sees when they open the dashboard.

AC-14 opens the whole app, as a new visitor would, and checks it opens on
Overview with one headline answer for each of the four areas. AC-15 opens the
Overview screen and reads the ranked bars: the change in each area since
1985-86, and which bar is highlighted. The numbers behind the bars are
reconciled in tests/test_fouls_and_change.py (Issue #16).
"""

import base64
import json
from pathlib import Path

import numpy as np
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from dashboard import charts

ROOT = Path(__file__).resolve().parent.parent

AREAS = ["Three-pointer", "Home court", "Rest", "Referees"]


def open_app(path: str) -> AppTest:
    # Forget any secrets an earlier test left in Streamlit's memory (the
    # connection tests load a placeholder password), so this one reads the
    # project's own .streamlit/secrets.toml.
    st.secrets._reset()
    app = AppTest.from_file(str(ROOT / path), default_timeout=60).run()
    assert not app.exception
    assert not app.error
    return app


@pytest.fixture(scope="module")
def new_visit(engine):
    """The whole app, opened the way a new visitor opens it."""
    return open_app("streamlit_app.py")


@pytest.fixture(scope="module")
def overview(engine):
    """The Overview screen on its own."""
    return open_app("views/overview.py")


def _values(array) -> list:
    """A list from one array in a chart's specification (plain, or packed as base64)."""
    if isinstance(array, dict) and "bdata" in array:
        packed = np.frombuffer(base64.b64decode(array["bdata"]), dtype=np.dtype(array["dtype"]))
        return [float(v) for v in packed]
    return list(array)


def bars(app) -> dict:
    """The ranked bars, read from the chart: area -> (change, color), top to bottom."""
    drawn = app.get("plotly_chart")
    assert len(drawn) == 1, f"expected one chart, found {len(drawn)}"
    bar = json.loads(drawn[0].proto.spec)["data"][0]
    colors = bar["marker"]["color"]
    return {
        area: (change, color)
        for area, change, color in zip(_values(bar["y"]), _values(bar["x"]), colors)
    }


def test_ac14_overview_first_with_four_headlines(new_visit):
    assert [t.value for t in new_visit.title] == ["Overview"]
    tiles = [m.label for m in new_visit.metric]
    assert tiles == AREAS  # one headline answer per area, in design order
    values = {m.label: m.value for m in new_visit.metric}
    assert values["Three-pointer"] == "38.7%"
    assert values["Home court"] == "58.0%"
    assert values["Rest"] == "13.4"
    assert values["Referees"].startswith("0.90")


def test_ac15_overview_changes_and_highlight(overview):
    result = bars(overview)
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
    labels = json.loads(overview.get("plotly_chart")[0].proto.spec)["data"][0]["texttemplate"]
    assert labels == "%{x:+.0%}"  # written +931%, -11%
