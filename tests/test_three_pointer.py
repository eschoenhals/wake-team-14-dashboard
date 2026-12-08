"""Issue #10: how often the team with more threes, or better three-point
shooting, wins (spec questions 2 and 3, AC-3 and AC-4)."""

from conftest import scalar
from dashboard.metrics import better_shooting_win_share, more_threes_win_share

# Each check reaches the answer a different way from the metric function: it
# works out the winner and loser of every game first, then compares them.
MORE_THREES_WINS = """
SELECT COUNT(*) FROM game
WHERE season_type = 'Regular Season' AND RIGHT(season_id, 4) = '2022'
  AND ((wl_home = 'W' AND fg3a_home > fg3a_away)
    OR (wl_home = 'L' AND fg3a_away > fg3a_home))
"""
MORE_THREES_GAMES = """
SELECT COUNT(*) FROM game
WHERE season_type = 'Regular Season' AND RIGHT(season_id, 4) = '2022'
  AND fg3a_home <> fg3a_away
"""
# Cross-multiplied, so no division: made_h/att_h > made_a/att_a
# is the same as made_h*att_a > made_a*att_h when both attempts are positive.
BETTER_SHOOTING_WINS = """
SELECT COUNT(*) FROM game
WHERE season_type = 'Regular Season' AND RIGHT(season_id, 4) = '2022'
  AND fg3a_home > 0 AND fg3a_away > 0
  AND ((wl_home = 'W' AND fg3m_home * fg3a_away > fg3m_away * fg3a_home)
    OR (wl_home = 'L' AND fg3m_away * fg3a_home > fg3m_home * fg3a_away))
"""
BETTER_SHOOTING_GAMES = """
SELECT COUNT(*) FROM game
WHERE season_type = 'Regular Season' AND RIGHT(season_id, 4) = '2022'
  AND fg3a_home > 0 AND fg3a_away > 0
  AND fg3m_home * fg3a_away <> fg3m_away * fg3a_home
"""


def test_win_shares_reconcile(engine):
    """Both win shares on screen match a game-by-game winner/loser count."""
    more = more_threes_win_share(engine).iloc[0]
    assert int(more["wins"]) == int(scalar(engine, MORE_THREES_WINS))
    assert int(more["games"]) == int(scalar(engine, MORE_THREES_GAMES))
    assert round(float(more["win_share"]), 6) == round(
        scalar(engine, MORE_THREES_WINS) / scalar(engine, MORE_THREES_GAMES), 6
    )

    better = better_shooting_win_share(engine).iloc[0]
    assert int(better["wins"]) == int(scalar(engine, BETTER_SHOOTING_WINS))
    assert int(better["games"]) == int(scalar(engine, BETTER_SHOOTING_GAMES))
    assert round(float(better["win_share"]), 6) == round(
        scalar(engine, BETTER_SHOOTING_WINS) / scalar(engine, BETTER_SHOOTING_GAMES), 6
    )


def test_ac3_more_threes_51_9_of_1177(engine):
    """AC-3: the team attempting more threes won 51.9% of 1,177 games."""
    row = more_threes_win_share(engine).iloc[0]
    assert int(row["games"]) == 1177
    assert round(float(row["win_share"]) * 100, 1) == 51.9


def test_ac4_better_shooting_70_7_of_1216(engine):
    """AC-4: the team making a higher percentage of its threes won 70.7% of 1,216 games."""
    row = better_shooting_win_share(engine).iloc[0]
    assert int(row["games"]) == 1216
    assert round(float(row["win_share"]) * 100, 1) == 70.7
