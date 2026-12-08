"""The Home court screen (Issue #20): what the reader sees when they open it.

These tests open views/home_court.py the way a reader would and read what is
drawn: the two number tiles, the headlines and captions, and the trend line's
points. They check AC-5, AC-6 and AC-7 in spec.md. The numbers behind the
tiles are reconciled in tests/test_home_court.py (Issue #11).
"""

import base64
import json
from pathlib import Path

import numpy as np
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
SCREEN = str(ROOT / "views" / "home_court.py")

UNUSUAL = {"1998-99", "2011-12", "2019-20", "2020-21"}


@pytest.fixture(scope="module")
def screen(engine):
    """The Home court screen, opened once and read by every test below."""
    # Forget any secrets an earlier test left in Streamlit's memory (the
    # connection tests load a placeholder password), so this one reads the
    # project's own .streamlit/secrets.toml.
    st.secrets._reset()
    app = AppTest.from_file(SCREEN, default_timeout=60).run()
    assert not app.exception
    assert not app.error
    return app


def tile(app, label: str):
    """The number tile with this label."""
    matches = [m for m in app.metric if m.label == label]
    assert len(matches) == 1, f"expected one tile called {label!r}, found {len(matches)}"
    return matches[0]


def everything_on_screen(app) -> str:
    """All the text a reader could see: tiles, headlines and captions."""
    parts = []

    def walk(block):
        for child in block:
            if hasattr(child, "proto"):
                parts.append(str(child.proto))
            if hasattr(child, "children"):
                walk(child.children.values())

    walk(app.main.children.values())
    return "\n".join(parts)


def _values(array) -> list:
    """A list from one array in a chart's specification (plain, or packed as base64)."""
    if isinstance(array, dict) and "bdata" in array:
        packed = np.frombuffer(base64.b64decode(array["bdata"]), dtype=np.dtype(array["dtype"]))
        return [None if np.isnan(v) else float(v) for v in packed]
    return list(array)


def trend_chart(app) -> dict:
    """The season trend, read from the chart: the line's points and the marked seasons."""
    charts = app.get("plotly_chart")
    assert len(charts) == 1, f"expected one chart, found {len(charts)}"
    spec = json.loads(charts[0].proto.spec)
    line = next(t for t in spec["data"] if t.get("mode", "lines") == "lines")
    markers = [t for t in spec["data"] if t.get("mode") == "markers"]
    return {
        "line": dict(zip(_values(line["x"]), _values(line["y"]))),
        "marked": [season for t in markers for season in _values(t["x"])],
    }


def test_ac5_home_court_screen_win_share(screen):
    home_win = tile(screen, "Home win share")
    assert home_win.value == "58.0%"
    assert "65.4%" in home_win.delta
    line = trend_chart(screen)["line"]
    assert round(line["1985-86"], 3) == 0.654
    assert round(line["2022-23"], 3) == 0.580


def test_ac6_home_court_trend_marks_unusual(screen):
    chart = trend_chart(screen)
    assert set(chart["marked"]) == UNUSUAL
    assert chart["line"]["2012-13"] is None  # no games on file: a gap, not a point
    assert len(chart["line"]) == 38  # every season, 1985-86 to 2022-23


def test_ac7_home_court_screen_margin(screen):
    margin = tile(screen, "Home margin")
    assert margin.value.startswith("2.5")
    assert "2.3" in margin.delta
    assert "1,230 games" in everything_on_screen(screen)
