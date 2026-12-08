"""The Playoffs screen (Issue #23): what the reader sees when they open it.

These tests open views/playoffs.py the way a reader would and read what is
drawn: the four number tiles, the animated comparison (which replaced the table
in Make it yours), and the caption. They check AC-16 and
AC-17 in spec.md. The numbers behind them are reconciled in
tests/test_playoffs.py (Issue #17).
"""

import json
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
SCREEN = str(ROOT / "views" / "playoffs.py")

# The table as design.md draws it: each measure, regular season then playoffs.
ROWS = [
    ("Three-point share", "33.9%", "36.1%"),
    ("More-threes win share", "50.8%", "51.9%"),
    ("Better-shooting win share", "70.7%", "72.7%"),
    ("Home win share", "57.3%", "59.1%"),
    ("Home margin", "2.3", "3.8"),
    ("Fouls per game", "40.3", "42.4"),
    ("Total points per game", "215.0", "210.7"),
]

# The four tiles, left to right: the playoff figure, then the regular season's.
TILES = [
    ("Home margin", "3.8", "vs 2.3"),
    ("Three-point share", "36.1%", "vs 33.9%"),
    ("Fouls per game", "42.4", "vs 40.3"),
    ("Home win share", "59.1%", "vs 57.3%"),
]


@pytest.fixture(scope="module")
def screen(engine):
    """The Playoffs screen, opened once and read by every test below."""
    # Forget any secrets an earlier test left in Streamlit's memory, so this
    # one reads the project's own .streamlit/secrets.toml.
    st.secrets._reset()
    app = AppTest.from_file(SCREEN, default_timeout=60).run()
    assert not app.exception
    assert not app.error
    return app


# The animation's name for each measure in ROWS, in the same order.
ANIMATION_KEYS = [
    "three_share", "more_threes", "better_shooting", "home_win", "home_margin", "fouls", "total_points",
]


def animation_numbers(screen) -> dict:
    """The numbers handed to the animation, read from its frame."""
    frames = screen.get("iframe")
    assert len(frames) == 1, "the animated comparison is not on the screen"
    html = frames[0].proto.srcdoc
    start = html.index("const DATA = ") + len("const DATA = ")
    return json.JSONDecoder().raw_decode(html[start:])[0]["playoffs"]


def test_ac16_playoffs_screen_table(screen):
    assert len(screen.dataframe) == 0, "the old table should be gone"
    numbers = animation_numbers(screen)
    for (measure, regular, playoffs), key in zip(ROWS, ANIMATION_KEYS):
        assert f"{numbers['regular'][key]:.1f}" == regular.rstrip("%"), measure
        assert f"{numbers['playoffs'][key]:.1f}" == playoffs.rstrip("%"), measure

    assert [m.label for m in screen.metric] == [label for label, _, _ in TILES]
    for tile, (label, value, comparison) in zip(screen.metric, TILES):
        assert tile.value.startswith(value), label
        assert comparison in tile.delta, label


def test_ac17_playoffs_screen_game_counts(screen):
    captions = " ".join(c.value for c in screen.caption)
    assert "11,979 regular-season" in captions
    assert "838 playoff games" in captions
    assert "168 playoff games are from the two COVID seasons" in captions
