"""Issue #12: the rest table (one row per team per game) and what a back-to-back
costs a team in points (spec question 6, AC-8)."""

from conftest import scalar
from dashboard.metrics import back_to_back_cost, rest_table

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
