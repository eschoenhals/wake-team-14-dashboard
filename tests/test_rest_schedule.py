"""Issue #12: the rest table (one row per team per game) and what a back-to-back
costs a team in points (spec question 6, AC-8); Issue #13: how shooting and
scoring drop on the second night (question 7, AC-9)."""

import pytest

from conftest import scalar
from dashboard import charts
from dashboard.metrics import back_to_back_cost, back_to_back_drops, read_sql, rest_table

# Each check reaches the answer a different way from the metric function: it asks,
# for every team game, whether the same team has an earlier game (EXISTS), and
# whether one was played the day before, instead of lining games up in order.
TEAM_GAMES = """
SELECT game_id, game_date, team_id_home AS team_id, 'home' AS venue,
       pts_home - pts_away AS margin
FROM game WHERE season_type = 'Regular Season' AND RIGHT(season_id, 4) = '2022'
UNION ALL
SELECT game_id, game_date, team_id_away, 'road', pts_away - pts_home
FROM game WHERE season_type = 'Regular Season' AND RIGHT(season_id, 4) = '2022'
"""

# "Rested" = has an earlier game, but none the day before. "Back-to-back" = a game
# the day before. A team's first game of the season is in neither group.
def _group(venue: str, back_to_back: bool) -> str:
    if back_to_back:
        rule = f"""EXISTS (SELECT 1 FROM ({TEAM_GAMES}) p
                           WHERE p.team_id = g.team_id AND p.game_date = g.game_date - 1)"""
    else:
        rule = f"""EXISTS (SELECT 1 FROM ({TEAM_GAMES}) p
                           WHERE p.team_id = g.team_id AND p.game_date < g.game_date)
                   AND NOT EXISTS (SELECT 1 FROM ({TEAM_GAMES}) p
                           WHERE p.team_id = g.team_id AND p.game_date = g.game_date - 1)"""
    return f"FROM ({TEAM_GAMES}) g WHERE g.venue = '{venue}' AND {rule}"


def _independent_cost(engine, venue: str) -> float:
    rested = scalar(engine, f"SELECT AVG(g.margin) {_group(venue, False)}")
    b2b = scalar(engine, f"SELECT AVG(g.margin) {_group(venue, True)}")
    return float(rested) - float(b2b)


def _independent_b2b_games(engine, venue: str) -> int:
    return int(scalar(engine, f"SELECT COUNT(*) {_group(venue, True)}"))


def test_ac8_rest_table_has_one_row_per_team_per_game(engine):
    """Every team game appears once, except each team's first game of the season."""
    table = rest_table(engine)
    all_team_games = int(scalar(engine, f"SELECT COUNT(*) FROM ({TEAM_GAMES}) t"))
    teams = int(scalar(engine, f"SELECT COUNT(DISTINCT team_id) FROM ({TEAM_GAMES}) t"))
    assert len(table) == all_team_games - teams
    assert not table.duplicated(["game_id", "team_id"]).any()
    assert set(table["venue"]) == {"road", "home"}


def test_back_to_back_cost_reconciles(engine):
    """The cost and game counts on screen match a team-by-team check in SQL."""
    cost = back_to_back_cost(engine).set_index("venue")
    for venue in ("road", "home"):
        assert round(float(cost.loc[venue, "cost"]), 6) == round(_independent_cost(engine, venue), 6)
        assert int(cost.loc[venue, "back_to_back_games"]) == _independent_b2b_games(engine, venue)


def test_ac8_cost_road_3_2_home_1_1(engine):
    """Given 2022-23, a back-to-back costs 3.2 points on the road (238 games) and 1.1 at home (163)."""
    cost = back_to_back_cost(engine).set_index("venue")
    assert round(float(cost.loc["road", "cost"]), 1) == 3.2
    assert int(cost.loc["road", "back_to_back_games"]) == 238
    assert round(float(cost.loc["home", "cost"]), 1) == 1.1
    assert int(cost.loc["home", "back_to_back_games"]) == 163


# ---------------------------------------------------------------------------
# Issue #13: shooting drop and scoring drop on back-to-backs (question 7, AC-9).


# Independent path: each team game is joined to that team's game the day before
# (if any) and to the team's first game date, instead of lining games up in
# order. Totals are added up per venue and group, then divided in Python.
DROP_TOTALS = """
WITH team_games AS (
    SELECT game_date, team_id_home AS team_id, 'home' AS venue,
           fgm_home AS fgm, fga_home AS fga, pts_home AS pts
    FROM game WHERE season_type = 'Regular Season' AND RIGHT(season_id, 4) = '2022'
    UNION ALL
    SELECT game_date, team_id_away, 'road', fgm_away, fga_away, pts_away
    FROM game WHERE season_type = 'Regular Season' AND RIGHT(season_id, 4) = '2022'
),
first_games AS (
    SELECT team_id, MIN(game_date) AS first_date FROM team_games GROUP BY team_id
),
day_before AS (
    SELECT DISTINCT team_id, game_date + 1 AS next_day FROM team_games
)
SELECT g.venue,
       d.team_id IS NOT NULL AS back_to_back,
       SUM(g.fgm) AS fgm, SUM(g.fga) AS fga, SUM(g.pts) AS pts, COUNT(*) AS games
FROM team_games AS g
JOIN first_games AS f ON f.team_id = g.team_id AND g.game_date > f.first_date
LEFT JOIN day_before AS d ON d.team_id = g.team_id AND d.next_day = g.game_date
GROUP BY 1, 2
"""


def _independent_drops(engine) -> dict:
    """venue -> (shooting_drop in pp, scoring_drop in points, back-to-back games)."""
    totals = read_sql(engine, DROP_TOTALS).set_index(["venue", "back_to_back"])
    result = {}
    for venue in ("road", "home"):
        rested, b2b = totals.loc[(venue, False)], totals.loc[(venue, True)]
        shooting = 100 * (rested["fgm"] / rested["fga"] - b2b["fgm"] / b2b["fga"])
        scoring = rested["pts"] / rested["games"] - b2b["pts"] / b2b["games"]
        result[venue] = (float(shooting), float(scoring), int(b2b["games"]))
    return result


def test_drops_reconcile(engine):
    """The shooting and scoring drops on screen match a join-based check, venue by venue."""
    drops = back_to_back_drops(engine)
    assert list(drops["venue"]) == ["road", "home"]
    expected = _independent_drops(engine)
    for row in drops.itertuples():
        shooting, scoring, games = expected[row.venue]
        assert float(row.shooting_drop) == pytest.approx(shooting, abs=1e-9), row.venue
        assert float(row.scoring_drop) == pytest.approx(scoring, abs=1e-9), row.venue
        assert int(row.back_to_back_games) == games, row.venue


def test_ac9_shooting_and_scoring_drop(engine):
    """Given 2022-23, shooting drops 0.9 pp on the road and 0.3 at home; scoring 0.7 and 0.9."""
    drops = back_to_back_drops(engine).set_index("venue")
    assert charts.fmt(drops.loc["road", "shooting_drop"], "decimal") == "0.9"
    assert charts.fmt(drops.loc["home", "shooting_drop"], "decimal") == "0.3"
    assert charts.fmt(drops.loc["road", "scoring_drop"], "decimal") == "0.7"
    assert charts.fmt(drops.loc["home", "scoring_drop"], "decimal") == "0.9"
