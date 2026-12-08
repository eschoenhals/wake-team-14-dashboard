"""Issue #19: what a reader sees on the Three-pointer screen (AC-1, 3, 4, 6).

Each test opens the app, goes to the screen, and reads its tiles, headlines,
captions and charts. The figures behind them are reconciled against
independent SQL in test_three_pointer.py (question 1) and test_win_shares.py
(questions 2 and 3).
"""

import base64
import json
import math
from pathlib import Path

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from dashboard import charts

ROOT = Path(__file__).resolve().parent.parent
UNUSUAL = ["1998-99", "2011-12", "2019-20", "2020-21"]


@pytest.fixture(scope="module")
def screen(engine):
    """The Three-pointer screen as a new visitor sees it (full season range)."""
    app = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=30).run()
    app.switch_page("views/three_pointer.py").run()
    assert not app.exception
    return app


def tile(app, words: str):
    """The number tile whose label contains `words`."""
    found = [m for m in app.metric if words in m.label.lower()]
    assert len(found) == 1, f"the screen has no '{words}' tile"
    return found[0]


def headlines(app) -> list[str]:
    return [h.value for h in app.subheader]


def captions(app) -> str:
    return " ".join(c.value for c in app.caption)


def traces(app, kind: str) -> list[dict]:
    """The traces of one kind ("scatter" or "bar") across the screen's charts."""
    specs = [json.loads(chart.proto.spec) for chart in app.get("plotly_chart")]
    return [t for spec in specs for t in spec["data"] if t["type"] == kind]


def values(data) -> list:
    """A trace's values as a list; Plotly packs number columns into bytes."""
    if isinstance(data, dict):
        return np.frombuffer(base64.b64decode(data["bdata"]), dtype=data["dtype"]).tolist()
    return data


def trend(app) -> dict:
    """The season trend line, as {season: share}."""
    lines = [t for t in traces(app, "scatter") if t["mode"] == "lines"]
    assert len(lines) == 1, "the screen has no season trend line"
    return dict(zip(values(lines[0]["x"]), values(lines[0]["y"])))


def bar(app, words: str) -> str:
    """The value on the bar whose label contains `words`, written as a percent."""
    found = [
        share
        for t in traces(app, "bar")
        for label, share in zip(values(t["y"]), values(t["x"]))
        if words in label.lower()
    ]
    assert len(found) == 1, f"the screen has no '{words}' bar"
    return charts.fmt(found[0], "percent")


def test_ac1_three_pointer_screen_shows_share(screen):
    share = trend(screen)
    assert charts.fmt(share["1985-86"], "percent") == "3.8%"
    assert charts.fmt(share["2022-23"], "percent") == "38.7%"

    # The tile gives today's share against where it started.
    today = tile(screen, "three-point share")
    assert today.value == "38.7%"
    assert "3.8%" in today.delta and "1985-86" in today.delta

    # The headline states the answer with both numbers.
    assert any("3.8%" in h and "38.7%" in h for h in headlines(screen))


def test_ac3_three_pointer_screen_more_threes(screen):
    more = tile(screen, "more-threes")
    assert more.value == "51.9%"
    assert "50%" in more.delta  # against a coin flip

    assert bar(screen, "more threes") == "51.9%"
    assert any("51.9%" in h for h in headlines(screen))
    assert "1,177" in captions(screen) and "2022-23" in captions(screen)


def test_ac4_three_pointer_screen_better_shooting(screen):
    better = tile(screen, "better-shooting")
    assert better.value == "70.7%"
    assert "50%" in better.delta  # against a coin flip

    assert bar(screen, "better") == "70.7%"
    assert any("70.7%" in h for h in headlines(screen))
    assert "1,216" in captions(screen) and "2022-23" in captions(screen)


def test_ac6_three_pointer_trend_marks_unusual(screen):
    share = trend(screen)
    # 2012-13 keeps its place on the axis with no value, and it is the only gap.
    assert [s for s, v in share.items() if v is None or math.isnan(v)] == ["2012-13"]
    lines = [t for t in traces(screen, "scatter") if t["mode"] == "lines"]
    assert not lines[0].get("connectgaps"), "the line is drawn across the 2012-13 gap"

    # Exactly the four unusual seasons carry a marker, each with its label.
    markers = [t for t in traces(screen, "scatter") if t["mode"] == "markers"]
    assert len(markers) == 1, "the unusual seasons are not marked"
    assert values(markers[0]["x"]) == UNUSUAL
    assert markers[0]["customdata"] == ["Shortened", "Shortened", "COVID", "COVID"]
