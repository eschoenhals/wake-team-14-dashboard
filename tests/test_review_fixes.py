"""Issue #53: the fixes chosen in the dashboard review (AC-18 to AC-27 in spec.md).

Each test opens a screen the way a reader would and checks the words, the
chart or the frame the criterion is about. No figure here is new: the numbers
are already reconciled to independent SQL in test_referees.py,
test_three_pointer.py, test_win_shares.py, test_rest_schedule.py,
test_overview.py, test_home_court.py and test_playoffs.py.

Three checks (AC-20, AC-25, AC-27) are about what the animated pages show once
they have run, so they open them in a hidden Chrome or Edge window.
"""

import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import unquote

import numpy as np
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent

BROWSERS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
]
# The width a frame gets on a desktop screen: a small laptop and a large monitor.
DESKTOP_WIDTHS = [960, 1400]


@pytest.fixture(scope="module", autouse=True)
def forget_cached_answers():
    """Leave no cached answer behind for the connection tests that follow."""
    yield
    st.cache_data.clear()


def open_screen(name: str) -> AppTest:
    st.secrets._reset()
    app = AppTest.from_file(str(ROOT / "views" / f"{name}.py"), default_timeout=90).run()
    assert not app.exception
    assert not app.error
    return app


def takeaway(app) -> str:
    """The screen's opening sentence, lower case."""
    return app.subheader[0].value.lower()


def tile(app, label: str):
    matches = [m for m in app.metric if m.label == label]
    assert len(matches) == 1, f"expected one tile called {label!r}, found {len(matches)}"
    return matches[0]


def in_browser(html: str, script: str, width: int = 1100):
    """Open a page in a hidden browser and return what `script` evaluates to on it."""
    browser = next((b for b in BROWSERS if Path(b).is_file()), None) or shutil.which("chromium")
    if browser is None:
        pytest.skip("No Chrome or Edge found to open the animated page")
    probe = (
        "<script>setTimeout(() => document.documentElement.setAttribute('data-probe',"
        f" encodeURIComponent(JSON.stringify({script}))), 800)</script>"
    )
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        page = Path(folder) / "page.html"
        page.write_text(html.replace("</body></html>", probe + "</body></html>"), encoding="utf-8")
        dom = subprocess.run(
            [browser, "--headless=new", "--disable-gpu", "--user-data-dir=" + os.path.join(folder, "profile"),
             f"--window-size={width},600", "--virtual-time-budget=5000", "--dump-dom", page.as_uri()],
            capture_output=True, timeout=90,
        ).stdout.decode("utf-8", "ignore")
    found = re.search(r'data-probe="([^"]*)"', dom)
    assert found, "the browser did not finish drawing the page"
    return json.loads(unquote(found.group(1)))


def values(array) -> list:
    """A list from one array in a chart's specification (plain, or packed as base64)."""
    if isinstance(array, dict) and "bdata" in array:
        return np.frombuffer(base64.b64decode(array["bdata"]), dtype=np.dtype(array["dtype"])).tolist()
    return list(array)


def test_ac18_referee_takeaway_says_only_fouls_clearly_differ(engine):
    said = takeaway(open_screen("referees"))
    assert "barely" in said
    clear, barely = said.split("barely", 1)
    assert "clearly" in clear and "luck" in clear and "fouls" in clear
    assert "home win share" not in clear and "total points" not in clear
    assert "total points" in barely and "home win share" in barely


def test_ac19_trend_headline_says_share_slipped_in_2022_23(engine):
    headline = open_screen("three_pointer").subheader[1].value
    assert "rose from 3.8% to 38.7%" in headline
    assert "slipped" in headline
    assert "2022-23" in headline
    assert "39.9%" in headline


def test_ac20_each_cover_card_states_an_answer(engine):
    frame = open_screen("cover").get("iframe")[0].proto.srcdoc
    cards = in_browser(frame, "[...document.querySelectorAll('.tile')].map(t => t.innerText)")
    answers = [
        ("Three-pointer", "shooting threes well wins more than taking more"),
        ("Home court", "the home edge has shrunk"),
        ("Rest", "a back-to-back costs road teams 3.2 points"),
        ("Referees", "foul calls vary by referee but winners barely do"),
    ]
    assert len(cards) == len(answers)
    for card, (area, answer) in zip(cards, answers):
        shown = " ".join(card.split()).lower()
        assert shown.startswith(area.lower())
        assert answer in shown, f"the {area} card gives no answer"


def test_ac21_playoffs_takeaway_and_caption_cover_all_measures(engine):
    app = open_screen("playoffs")
    said = takeaway(app)
    for claim in ["more threes", "foul more", "score less", "home"]:
        assert claim in said, f"the takeaway does not say playoff teams {claim}"

    measures = [
        "three-point share", "more-threes win share", "better-shooting win share",
        "home win share", "home margin", "fouls per game", "total points",
    ]
    captions = [c.value.lower() for c in app.caption if "2013-14 to 2022-23" in c.value]
    assert captions, "no caption gives the seasons"
    missing = [m for m in measures if m not in captions[0]]
    assert not missing, f"the caption leaves out {missing}"


def test_ac22_rest_headline_covers_road_and_home(engine):
    headlines = [h.value.lower() for h in open_screen("rest_and_schedule").subheader]
    found = [h for h in headlines if "shoot" in h and "score" in h]
    assert len(found) == 1, "expected one shooting and scoring headline"
    headline = found[0]
    assert "road" in headline and "home" in headline
    # Shooting drop: road 0.9, home 0.3. Scoring drop: road 0.7, home 0.9.
    assert headline.count("0.9") >= 2 and "0.7" in headline and "0.3" in headline


def test_ac23_home_trend_axis_starts_at_50_percent(engine):
    app = open_screen("home_court")
    for start, end in [("1985-86", "2022-23"), ("2018-19", "2022-23")]:
        app.sidebar.select_slider[0].set_range(start, end).run()
        spec = json.loads(app.get("plotly_chart")[0].proto.spec)
        axis_range = spec["layout"]["yaxis"].get("range")
        assert axis_range, f"the axis has no fixed start for {start} to {end}"
        assert axis_range[0] == pytest.approx(0.5)


def test_ac24_explore_banner_names_the_cover(engine):
    banner = " ".join(i.value for i in open_screen("explore").info)
    assert "Cover" in banner
    assert "Overview" not in banner


def test_ac25_shot_mountain_frame_fits_without_scrolling(engine, monkeypatch):
    drawn = []
    real_iframe = st.iframe

    def record(src, **options):
        drawn.append((src, options.get("height", "content")))
        return real_iframe(src, **options)

    monkeypatch.setattr(st, "iframe", record)
    open_screen("three_pointer")
    assert len(drawn) == 1, "the shot mountain is not on the screen"
    page, height = drawn[0]
    if height == "content":  # Streamlit sizes the frame to the page
        return
    for width in DESKTOP_WIDTHS:
        needed = in_browser(page, "document.querySelector('.wrap').offsetHeight", width)
        assert height >= needed, f"at {width}px wide the page needs {needed}px, the frame gives {height}px"


def test_ac26_change_bars_ordered_by_size_of_change(engine):
    spec = json.loads(open_screen("cover").get("plotly_chart")[0].proto.spec)
    bar, axis = spec["data"][0], spec["layout"]["yaxis"]
    change = dict(zip(values(bar["y"]), values(bar["x"])))
    # The areas as the reader sees them, top bar first.
    order = axis.get("categoryorder", "trace")
    if order == "total ascending":
        bottom_up = sorted(change, key=change.get)
    elif order == "total descending":
        bottom_up = sorted(change, key=change.get, reverse=True)
    elif order == "array":
        bottom_up = list(axis["categoryarray"])
    else:
        bottom_up = list(change)
    top_down = bottom_up if axis.get("autorange") == "reversed" else bottom_up[::-1]
    assert [round(change[area] * 100) for area in top_down] == [931, -40, -21, -11]


def test_ac27_headline_numbers_show_units(engine):
    assert "points" in tile(open_screen("home_court"), "Home margin").value

    referees = open_screen("referees")
    assert "per game" in tile(referees, "Fouls gap").value
    assert "per game" in tile(referees, "Points gap").value
    assert "percentage points" in tile(referees, "Home win share gap").value

    playoffs = open_screen("playoffs")
    assert "points" in tile(playoffs, "Home margin").value
    animation = in_browser(playoffs.get("iframe")[0].proto.srcdoc, "document.querySelector('.wrap').innerText")
    assert "pct" not in animation.lower()
    assert "percentage points" in animation
