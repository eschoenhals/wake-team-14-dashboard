"""Issue #16: fouls per game by season, and the change since 1985-86 for the
four areas (spec question 11, AC-15).

The reconciliation test checks fouls per game against an independent query that
counts each team's fouls as its own row, instead of adding both teams from one
game row. The acceptance test checks the four changes on the Overview, and that
only the three-pointer is highlighted in the ranked bars.
"""

from conftest import scalar
from dashboard import charts
from dashboard.metrics import change_since_1985, fouls_per_game

# Independent path: one row per team per game; a game has two such rows, so the
# average fouls per team game, times two, is fouls on both teams per game.
TEAM_FOULS = """
WITH team_games AS (
    SELECT season_id, season_type, pf_home AS pf FROM game
    UNION ALL
    SELECT season_id, season_type, pf_away FROM game
)
SELECT AVG(pf) * 2 FROM team_games
WHERE season_type = 'Regular Season' AND RIGHT(season_id, 4) = :year
"""

AREAS = ["Three-point share", "Home win share", "Fouls per game", "Back-to-backs per team"]


def test_fouls_per_game_reconciles(engine):
    """Every season's fouls per game match a team-by-team average in SQL."""
    shown = fouls_per_game(engine)
    assert len(shown) == 38  # 1985-86 to 2022-23, 2012-13 kept as a gap
    checked = 0
    for row in shown.dropna(subset=["fouls_per_game"]).itertuples():
        expected = scalar(engine, TEAM_FOULS, {"year": row.season[:4]})
        assert round(float(row.fouls_per_game), 6) == round(float(expected), 6), row.season
        checked += 1
    assert checked == 37
    gap = shown.set_index("season").loc["2012-13", "fouls_per_game"]
    assert gap != gap  # NaN: a gap, not a zero


def test_ac15_change_since_1985(engine):
    """Given 1985-86 and 2022-23, Overview shows +931%, -40%, -21%, -11%; only the three-pointer is highlighted."""
    shown = change_since_1985(engine)
    assert list(shown["area"]) == AREAS
    changes = dict(zip(shown["area"], (round(float(c) * 100) for c in shown["change"])))
    assert changes == {
        "Three-point share": 931,
        "Home win share": -11,
        "Fouls per game": -21,
        "Back-to-backs per team": -40,
    }

    # Each change is the spec's formula applied to the two season values.
    for row in shown.itertuples():
        assert round(float(row.change), 9) == round(
            (float(row.last_value) - float(row.first_value)) / float(row.first_value), 9
        ), row.area

    # The fouls end-points reconcile to the independent team-by-team average.
    fouls = shown.set_index("area").loc["Fouls per game"]
    assert round(float(fouls.first_value), 6) == round(float(scalar(engine, TEAM_FOULS, {"year": "1985"})), 6)
    assert round(float(fouls.last_value), 6) == round(float(scalar(engine, TEAM_FOULS, {"year": "2022"})), 6)

    # Drawn as ranked bars, only the three-pointer carries the accent color.
    fig = charts.ranked_bar(shown, "area", "change", kind="percent")
    colors = dict(zip(fig.data[0].y, fig.data[0].marker.color))
    assert colors["Three-point share"] == charts.ACCENT
    assert [a for a, c in colors.items() if c == charts.ACCENT] == ["Three-point share"]
