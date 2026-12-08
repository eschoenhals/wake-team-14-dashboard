"""Home court: how often the home team wins, and by how much (Issue #11).

The reconciliation test checks the screen's functions against independent
queries that work from one row per team per game and decide the winner from
the points scored, instead of reading the home team's W/L from one game row.
The acceptance tests check AC-5 and AC-7 in spec.md.
"""

import pytest

from dashboard import charts, metrics
from tests.conftest import scalar

# Independent path: one row per team per game, the winner decided by points
# (not by wl_home). Home win share = home team-rows that outscored their
# opponent ÷ home team-rows.
TEAM_GAME_HOME_WINS = """
WITH team_games AS (
    SELECT season_id, season_type, TRUE AS at_home, pts_home AS scored, pts_away AS allowed FROM game
    UNION ALL
    SELECT season_id, season_type, FALSE, pts_away, pts_home FROM game
)
SELECT COUNT(*) FILTER (WHERE scored > allowed)::float / COUNT(*)
FROM team_games
WHERE at_home AND season_type = 'Regular Season' AND RIGHT(season_id, 4) = :year
"""

# Independent path: the home teams' average points and the road teams' average
# points, each taken on its own, then subtracted.
TEAM_GAME_HOME_MARGIN = """
WITH team_games AS (
    SELECT season_id, season_type, TRUE AS at_home, pts_home AS pts FROM game
    UNION ALL
    SELECT season_id, season_type, FALSE, pts_away FROM game
)
SELECT AVG(pts) FILTER (WHERE at_home) - AVG(pts) FILTER (WHERE NOT at_home)
FROM team_games
WHERE season_type = 'Regular Season' AND RIGHT(season_id, 4) = :year
"""

GAMES_IN_SEASON = """
SELECT COUNT(DISTINCT game_id) FROM game
WHERE season_type = 'Regular Season' AND RIGHT(season_id, 4) = :year
"""


def season_name(year: int) -> str:
    return f"{year}-{str(year + 1)[-2:]}"


def test_home_court_reconciles(engine):
    shares = metrics.home_win_share(engine)
    checked = 0
    for row in shares.dropna(subset=["home_win_share"]).itertuples():
        year = row.season[:4]
        expected = scalar(engine, TEAM_GAME_HOME_WINS, {"year": year})
        assert row.home_win_share == pytest.approx(expected, abs=1e-9), row.season
        assert row.games == scalar(engine, GAMES_IN_SEASON, {"year": year}), row.season
        checked += 1
    assert checked == 37  # 1985-86 to 2022-23, less 2012-13

    margin = metrics.home_margin(engine).iloc[0]
    assert margin["home_margin"] == pytest.approx(
        float(scalar(engine, TEAM_GAME_HOME_MARGIN, {"year": "2022"})), abs=1e-9
    )
    assert margin["games"] == scalar(engine, GAMES_IN_SEASON, {"year": "2022"})


def test_ac5_home_win_share_1985_and_2022(engine):
    shares = metrics.home_win_share(engine)
    # The full season range: every season has a row, oldest first.
    assert list(shares["season"]) == [season_name(y) for y in range(1985, 2023)]
    by_season = shares.set_index("season")["home_win_share"]
    assert charts.fmt(by_season["1985-86"], "percent") == "65.4%"
    assert charts.fmt(by_season["2022-23"], "percent") == "58.0%"


def test_ac7_home_margin_2_5_over_1230(engine):
    margin = metrics.home_margin(engine)
    assert len(margin) == 1
    row = margin.iloc[0]
    assert charts.fmt(row["home_margin"], "decimal") == "2.5"
    assert charts.fmt(row["games"], "count") == "1,230"
