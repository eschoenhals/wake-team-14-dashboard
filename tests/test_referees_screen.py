"""The Referees screen (Issue #22): what the reader sees when they open it.

These tests open views/referees.py the way a reader would and read what is
drawn: the three number tiles, the headlines and captions, and the chart
specifications. They check AC-11, AC-12 and AC-13 in spec.md. The numbers
behind the tiles are reconciled in tests/test_referees.py (Issue #15).
"""

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from dashboard import metrics

ROOT = Path(__file__).resolve().parent.parent
SCREEN = str(ROOT / "views" / "referees.py")

# Every distinct referee name on file, as "First Last".
OFFICIAL_NAMES = """
SELECT DISTINCT TRIM(first_name) || ' ' || TRIM(last_name) AS full_name
FROM officials
WHERE first_name IS NOT NULL AND last_name IS NOT NULL
"""


@pytest.fixture(scope="module")
def screen(engine):
    """The Referees screen, opened once and read by every test below."""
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
    """All the text a reader could see: tiles, headlines, captions, and chart contents."""
    parts = []

    def walk(block):
        for child in block:
            if hasattr(child, "proto"):
                parts.append(str(child.proto))
            if hasattr(child, "children"):
                walk(child.children.values())

    walk(app.main.children.values())
    return "\n".join(parts)


def test_ac11_referees_screen_gaps(screen):
    fouls, points = tile(screen, "Fouls gap"), tile(screen, "Points gap")
    assert fouls.value.startswith("0.90")
    assert "0.47" in fouls.delta
    assert points.value.startswith("1.48")
    assert "1.39" in points.delta
    assert "69 referees" in everything_on_screen(screen)


def test_ac12_referees_screen_home_win_gap(screen):
    home = tile(screen, "Home win share gap")
    assert home.value.startswith("3.8")
    assert "3.5" in home.delta


def test_ac13_no_referee_names_on_screen(screen, engine):
    names = metrics.read_sql(engine, OFFICIAL_NAMES)["full_name"]
    assert len(names) > 69  # the check has real names to look for
    text = everything_on_screen(screen).lower()
    assert "referees" in text  # the screen did draw something to check
    shown = [name for name in names if name.lower() in text]
    assert shown == [], "referee names found on the screen"
