"""The animated pages added in Make it yours (Issue #29).

Samples 1 (opening) and 6 (playoffs switch) take their numbers from the
dashboard's own functions in dashboard/metrics.py, so the reconciliation tests
here check that the numbers handed to the animations match the figures in
spec.md. Samples 8, 9 and 11 read small prebuilt files from another database,
which cannot be reconciled to the team's database: their tests check only that
the files load and hold what the pages need.
"""

import json
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from dashboard import animations, metrics

ROOT = Path(__file__).resolve().parent.parent


def season(rows, label):
    return next(r for r in rows if r["label"] == label)


def test_opening_trends_reconcile_with_the_spec(engine):
    rows = animations.trends(engine)
    first, last = season(rows, "1985-86"), season(rows, "2022-23")
    assert (round(first["three_share"], 1), round(last["three_share"], 1)) == (3.8, 38.7)
    assert (round(first["home_win"], 1), round(last["home_win"], 1)) == (65.4, 58.0)
    assert (round(first["back_to_backs"], 1), round(last["back_to_backs"], 1)) == (22.2, 13.4)
    assert round(last["fouls"] / first["fouls"] - 1, 2) == -0.21  # -21% since 1985-86
    assert "2012-13" not in [r["label"] for r in rows]  # no games on file: no row
    assert season(rows, "2019-20")["note"] and not first["note"]  # unusual seasons are called out


def test_opening_referee_gap_reconciles_and_names_no_one(engine):
    ref = animations.referees(engine)
    assert round(ref["measures"]["fouls"]["gap"], 2) == 0.90
    assert round(ref["measures"]["fouls"]["luck"], 2) == 0.47
    assert set(ref) == {"measures"} and set(ref["measures"]) == {"fouls"}
    assert set(ref["measures"]["fouls"]) == {"gap", "luck"}  # no per-referee values, names or IDs


def test_playoffs_numbers_reconcile_with_the_spec(engine):
    data = animations.playoffs(engine)
    regular, playoffs = data["regular"], data["playoffs"]
    expected = {  # AC-16: regular season, then playoffs
        "three_share": (33.9, 36.1), "more_threes": (50.8, 51.9), "better_shooting": (70.7, 72.7),
        "home_win": (57.3, 59.1), "home_margin": (2.3, 3.8), "fouls": (40.3, 42.4),
        "total_points": (215.0, 210.7),
    }
    for key, (reg, po) in expected.items():
        assert (round(regular[key], 1), round(playoffs[key], 1)) == (reg, po), key
    table = metrics.playoff_comparison(engine).set_index("season_type")
    assert regular["games"] == table.loc["Regular Season", "games"]
    assert playoffs["games"] == table.loc["Playoffs", "games"]
    assert playoffs["covid_games"] == table.loc["Playoffs", "covid_games"]


def test_a_page_is_complete_and_carries_its_numbers():
    html = animations.page("playoffs.html", {"playoffs": {"regular": {}, "playoffs": {}}})
    assert html.startswith("<!doctype html>") and "const DATA =" in html
    assert "mountain3d" not in html  # only the 3D pages bring that helper


def test_explore_files_load_and_hold_what_the_pages_need():
    shots, grid, race = animations.shot_mountain(), animations.player_grid(), animations.career_race()
    assert shots["seasons"] and shots["hexes"] and shots["zones"]
    assert grid["hexes"] and grid["zones"]
    assert race["seasons"]
    names = animations.player_names()
    assert len(names) > 100 and animations.DEFAULT_PLAYER in names
    player = animations.player(names[animations.DEFAULT_PLAYER])
    assert player["name"] == animations.DEFAULT_PLAYER and player["seasons"]


@pytest.mark.parametrize("screen", ["cover", "explore", "playoffs", "three_pointer"])
def test_screens_with_animations_open_without_errors(engine, screen):
    st.secrets._reset()
    app = AppTest.from_file(str(ROOT / "views" / f"{screen}.py"), default_timeout=90).run()
    assert not app.exception
    assert not app.error
    assert app.get("iframe"), f"{screen} shows no animation"


def open_screen(name: str) -> AppTest:
    st.secrets._reset()
    return AppTest.from_file(str(ROOT / "views" / f"{name}.py"), default_timeout=90).run()


def frames_text(app) -> str:
    return " ".join(frame.proto.srcdoc for frame in app.get("iframe"))


def test_the_shot_mountain_is_on_three_pointer_and_not_on_explore(engine):
    body = (animations.HTML / "shot_mountain.html").read_text(encoding="utf-8")
    marker = next(line.strip() for line in body.splitlines()[1:] if len(line.strip()) > 40)
    assert marker in frames_text(open_screen("three_pointer"))
    explore = open_screen("explore")
    assert marker not in frames_text(explore)
    assert len(explore.get("iframe")) == 2  # one player's mountain, and the race


def test_the_playoffs_headline_appears_once(engine):
    app = open_screen("playoffs")
    headline = "Home margin is 3.8 points in the playoffs, 2.3 in the regular season"
    shown = [s.value for s in app.subheader]
    assert shown.count(headline) == 1
    assert 'id="head"' not in frames_text(app)  # the animation carries no heading of its own
    assert 'id="cap"' not in frames_text(app)


def test_the_shot_mountain_title_says_when_it_starts(engine):
    """The season range slider does not drive it: the title says which seasons it covers."""
    shots = animations.shot_mountain()
    first, last = shots["seasons"][0]["label"], shots["seasons"][-1]["label"]
    assert first == "2010-11"
    titles = [s.value for s in open_screen("three_pointer").subheader]
    assert f"The shot mountain, in 3D ({first} to {last})" in titles
