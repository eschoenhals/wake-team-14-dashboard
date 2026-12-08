"""The Rest and schedule screen (Issue #21): what the reader sees when they open it.

These tests open views/rest_and_schedule.py the way a reader would and read what
is drawn: the three number tiles, the three small bar charts and the season
trend. They check AC-6, AC-8, AC-9 and AC-10 in spec.md. The numbers behind the
screen are reconciled in tests/test_rest_schedule.py (Issues #12, #13 and #14).
"""

import json
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from dashboard import charts
from test_home_court_screen import UNUSUAL, _values, everything_on_screen, tile

ROOT = Path(__file__).resolve().parent.parent
SCREEN = str(ROOT / "views" / "rest_and_schedule.py")


@pytest.fixture(scope="module")
def screen(engine):
    """The Rest and schedule screen, opened once and read by every test below."""
    # Forget any secrets an earlier test left in Streamlit's memory (the
    # connection tests load a placeholder password), so this one reads the
    # project's own .streamlit/secrets.toml.
    st.secrets._reset()
    app = AppTest.from_file(SCREEN, default_timeout=60).run()
    assert not app.exception
    assert not app.error
    return app


def chart_specs(app) -> list[dict]:
    """Every chart on the screen, in the order a reader meets them."""
    return [json.loads(c.proto.spec) for c in app.get("plotly_chart")]


def bar_charts(app) -> list[dict]:
    """The three small bar charts as {label: value written to one decimal}.

    design.md draws them in this order: back-to-back cost, shooting drop,
    scoring drop.
    """
    bars = [s["data"][0] for s in chart_specs(app) if s["data"][0]["type"] == "bar"]
    assert len(bars) == 3, f"expected three bar charts, found {len(bars)}"
    return [
        {label: charts.fmt(value, "decimal") for label, value in zip(_values(b["y"]), _values(b["x"]))}
        for b in bars
    ]


def trend_chart(app) -> dict:
    """The season trend, read from the chart: the line's points and the marked seasons."""
    trends = [s for s in chart_specs(app) if s["data"][0]["type"] != "bar"]
    assert len(trends) == 1, f"expected one season trend, found {len(trends)}"
    line = next(t for t in trends[0]["data"] if t.get("mode") == "lines")
    markers = [t for t in trends[0]["data"] if t.get("mode") == "markers"]
    return {
        "line": dict(zip(_values(line["x"]), _values(line["y"]))),
        "marked": [season for t in markers for season in _values(t["x"])],
    }


def test_ac6_rest_trend_marks_unusual(screen):
    chart = trend_chart(screen)
    assert set(chart["marked"]) == UNUSUAL
    assert chart["line"]["2012-13"] is None  # no games on file: a gap, not a point
    assert len(chart["line"]) == 38  # every season, 1985-86 to 2022-23


def test_ac8_rest_screen_cost(screen):
    road = tile(screen, "Road cost (points)")
    assert road.value.startswith("3.2")
    assert "1.1" in road.delta
    assert bar_charts(screen)[0] == {"Road": "3.2", "Home": "1.1"}
    text = everything_on_screen(screen)
    assert "238 road" in text
    assert "163 home" in text


def test_ac9_rest_screen_drops(screen):
    road_shooting = tile(screen, "Road shooting drop (pct points)")
    assert road_shooting.value.startswith("0.9")
    assert "0.3" in road_shooting.delta
    _, shooting, scoring = bar_charts(screen)
    assert shooting == {"Road": "0.9", "Home": "0.3"}
    assert scoring == {"Road": "0.7", "Home": "0.9"}
    text = everything_on_screen(screen)
    assert "Shooting drop" in text
    assert "Scoring drop" in text


def test_ac10_rest_screen_back_to_backs(screen):
    per_team = tile(screen, "Back-to-backs per team (per 82 games)")
    assert per_team.value.startswith("13.4")
    assert "22.2" in per_team.delta
    assert "1985-86" in per_team.delta
    line = trend_chart(screen)["line"]
    assert round(line["1985-86"], 1) == 22.2
    assert round(line["2022-23"], 1) == 13.4
