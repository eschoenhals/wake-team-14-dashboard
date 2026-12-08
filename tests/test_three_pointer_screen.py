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
from tests.conftest import scalar
from tests.test_three_pointer import TEAM_GAME_SHARE, season_name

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


def test_ac2_three_pointer_slider_keeps_2022_figures(engine):
    # A fresh app: moving the slider must not disturb the other tests' screen.
    app = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=30).run()
    app.switch_page("views/three_pointer.py").run()
    assert not app.exception

    sliders = app.sidebar.select_slider
    assert len(sliders) == 1, "the sidebar has no season range slider"
    assert "season" in sliders[0].label.lower()
    assert list(sliders[0].value) == ["1985-86", "2022-23"]  # opens on the full range

    def bars():
        return [(values(t["y"]), values(t["x"])) for t in traces(app, "bar")]

    def tiles():
        return [(m.label, m.value, m.delta) for m in app.metric]

    # Everything that describes 2022-23, as it reads before the slider moves.
    tiles_before, bars_before = tiles(), bars()
    takeaway_before, win_headline_before = headlines(app)[0], headlines(app)[-1]
    win_caption_before = app.caption[-1].value

    sliders[0].set_range("2013-14", "2022-23").run()
    assert not app.exception

    # The trend shows only those 10 seasons, each matching an independent count.
    share = trend(app)
    assert list(share) == [season_name(year) for year in range(2013, 2023)]
    for season, on_screen in share.items():
        expected = scalar(engine, TEAM_GAME_SHARE, {"year": season[:4]})
        assert on_screen == pytest.approx(expected, abs=1e-9), season

    # Only the unusual seasons inside the range stay marked.
    markers = [t for t in traces(app, "scatter") if t["mode"] == "markers"]
    assert values(markers[0]["x"]) == ["2019-20", "2020-21"]

    # The 2022-23 figures do not change: tiles, bars, takeaway and their words.
    assert tiles() == tiles_before
    assert bars() == bars_before
    assert headlines(app)[0] == takeaway_before
    assert headlines(app)[-1] == win_headline_before
    assert app.caption[-1].value == win_caption_before

    # The words above the line follow the slider.
    first = charts.fmt(share["2013-14"], "percent")
    trend_headline = headlines(app)[1]
    assert first in trend_headline and "38.7%" in trend_headline
    assert "3.8%" not in trend_headline
    assert "2013-14 to 2022-23" in captions(app)
    assert "1985-86 to 2022-23" not in captions(app)


@pytest.fixture(scope="module")
def slid(engine):
    """A second app for moving the slider, so `screen` stays on the full range."""
    app = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=30).run()
    app.switch_page("views/three_pointer.py").run()
    assert not app.exception

    def move(start, end):
        app.sidebar.select_slider[0].set_range(start, end).run()
        assert not app.exception
        return app

    return move


def test_ac2_three_pointer_title_says_fell_when_share_fell(slid):
    app = slid("2021-22", "2022-23")
    assert "Three-point share fell from 39.9% to 38.7%" in headlines(app)


def test_ac2_three_pointer_one_season_shows_a_dot(slid):
    app = slid("2013-14", "2013-14")
    assert "Three-point share was 25.9% in 2013-14" in headlines(app)
    lines = [t for t in traces(app, "scatter") if "lines" in t["mode"]]
    assert lines[0]["mode"] == "lines+markers"


def test_ac2_three_pointer_empty_range_shows_note(slid):
    app = slid("2012-13", "2012-13")
    assert [i.value for i in app.info] == [
        "No data for 2012-13. Widen the filters to see results."
    ]
    assert not traces(app, "scatter")


def test_ac2_three_pointer_caption_names_missing_season(slid):
    note = "2012-13 has no games on file"
    assert note in captions(slid("2012-13", "2022-23"))
    assert note not in captions(slid("2013-14", "2022-23"))
