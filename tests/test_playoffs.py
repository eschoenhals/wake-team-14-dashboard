"""Issue #17: the playoffs beside the regular season, 2013-14 to 2022-23
(spec question 12, AC-16 and AC-17)."""

import pytest

from dashboard.metrics import playoff_comparison, read_sql

MEASURES = [
    "three_point_share",
    "more_threes_win_share",
    "better_shooting_win_share",
    "home_win_share",
    "home_margin",
    "fouls_per_game",
    "points_per_game",
]

# The check reaches each figure a different way from the metric function: it
# splits every game into two team rows (own numbers beside the opponent's) and
# decides who won from the points scored, not from the win/loss column.
BY_TEAM_ROWS = """
WITH games AS (
    SELECT * FROM game
    WHERE season_type IN ('Regular Season', 'Playoffs')
      AND RIGHT(season_id, 4) BETWEEN '2013' AND '2022'
),
team_games AS (
    SELECT season_type, season_id, game_id, TRUE AS at_home,
           pts_home AS pts, pts_away AS opp_pts, fga_home AS fga, pf_home AS pf,
           fg3a_home AS fg3a, fg3a_away AS opp_fg3a,
           fg3m_home AS fg3m, fg3m_away AS opp_fg3m
    FROM games
    UNION ALL
    SELECT season_type, season_id, game_id, FALSE,
           pts_away, pts_home, fga_away, pf_away,
           fg3a_away, fg3a_home,
           fg3m_away, fg3m_home
    FROM games
)
SELECT season_type,
       COUNT(DISTINCT game_id) AS games,
       COUNT(DISTINCT game_id)
           FILTER (WHERE RIGHT(season_id, 4) IN ('2019', '2020')) AS covid_games,
       SUM(fg3a)::float / SUM(fga) AS three_point_share,
       AVG((pts > opp_pts)::int)
           FILTER (WHERE fg3a > opp_fg3a) AS more_threes_win_share,
       AVG((pts > opp_pts)::int)
           FILTER (WHERE fg3a > 0 AND opp_fg3a > 0
                     AND fg3m * opp_fg3a > opp_fg3m * fg3a) AS better_shooting_win_share,
       AVG((pts > opp_pts)::int) FILTER (WHERE at_home) AS home_win_share,
       AVG(pts - opp_pts) FILTER (WHERE at_home) AS home_margin,
       2 * AVG(pf) AS fouls_per_game,
       2 * AVG(pts) AS points_per_game
FROM team_games
GROUP BY season_type
"""


def test_playoff_comparison_reconciles(engine):
    """Every figure in the comparison matches a team-by-team recount."""
    on_screen = playoff_comparison(engine).set_index("season_type")
    check = read_sql(engine, BY_TEAM_ROWS).set_index("season_type")
    for season_type in ["Regular Season", "Playoffs"]:
        for column in ["games", "covid_games", *MEASURES]:
            assert float(on_screen.loc[season_type, column]) == pytest.approx(
                float(check.loc[season_type, column]), abs=1e-6
            ), f"{column}, {season_type}"


def test_ac16_playoff_vs_regular_values(engine):
    """AC-16: the seven measures, regular season first and then playoffs."""
    table = playoff_comparison(engine)
    assert list(table["season_type"]) == ["Regular Season", "Playoffs"]

    def shown(column, scale=1):
        return [round(float(value) * scale, 1) for value in table[column]]

    assert shown("three_point_share", 100) == [33.9, 36.1]
    assert shown("more_threes_win_share", 100) == [50.8, 51.9]
    assert shown("better_shooting_win_share", 100) == [70.7, 72.7]
    assert shown("home_win_share", 100) == [57.3, 59.1]
    assert shown("home_margin") == [2.3, 3.8]
    assert shown("fouls_per_game") == [40.3, 42.4]
    assert shown("points_per_game") == [215.0, 210.7]


def test_ac17_game_counts_and_covid_note(engine):
    """AC-17: 11,979 and 838 games, 168 playoff games from the COVID seasons."""
    table = playoff_comparison(engine).set_index("season_type")
    assert int(table.loc["Regular Season", "games"]) == 11979
    assert int(table.loc["Playoffs", "games"]) == 838
    assert int(table.loc["Playoffs", "covid_games"]) == 168
