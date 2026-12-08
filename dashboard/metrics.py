"""The data layer: one function for each figure the dashboard shows.

Each function takes the database engine and returns a small DataFrame. The
heavy work (joining, filtering, adding up) happens in SQL on the server, so
only the finished numbers travel to the app. Queries on the course server
stop after 30 seconds; aggregating in SQL keeps them well under that.

The screens in streamlit_app.py call these functions; the tests in tests/
call the same functions and check their answers against the database.

Add one function here for each figure your spec defines.
"""

import pandas as pd
import sqlalchemy
from sqlalchemy import text


def read_sql(engine: sqlalchemy.Engine, sql: str, params: dict | None = None) -> pd.DataFrame:
    """Run one read-only query and hand back the rows.

    Values from filters go in `params` (written `:name` in the SQL), never
    pasted into the SQL text.
    """
    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def about(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """What this database is, in one row. Every course database has it."""
    return read_sql(engine, "SELECT display_name, description, granularity FROM meta.about")


def _win_share(
    engine: sqlalchemy.Engine, season_start: int, home_ahead: str, away_ahead: str, extra_filter: str
) -> pd.DataFrame:
    """How often the team that was ahead on some measure also won the game.

    `home_ahead` / `away_ahead` are fixed SQL conditions (never viewer input)
    that say which side was ahead; `extra_filter` drops games with no clear
    leader. Regular season only. Returns one row: wins, games, win_share.
    """
    # The three SQL pieces are pasted into the query text, so callers must pass
    # fixed constants written in the code, never anything a viewer typed or chose.
    return read_sql(
        engine,
        f"""
        SELECT COUNT(*) FILTER (WHERE won_by_leader) AS wins,
               COUNT(*) AS games,
               COUNT(*) FILTER (WHERE won_by_leader)::float / COUNT(*) AS win_share
        FROM (
            SELECT (wl_home = 'W' AND {home_ahead}) OR (wl_home = 'L' AND {away_ahead}) AS won_by_leader
            FROM game
            WHERE season_type = 'Regular Season'
              AND RIGHT(season_id, 4) = :season
              AND wl_home IN ('W', 'L')
              AND {extra_filter}
        ) AS games_with_a_leader
        """,
        {"season": str(season_start)},
    )


def more_threes_win_share(engine: sqlalchemy.Engine, season_start: int = 2022) -> pd.DataFrame:
    """Question 2: how often the team that attempted more threes won.

    One row for the season (regular season only; `season_start` is the year the
    season starts, 2022 for 2022-23). Games where both teams attempted the same
    number of threes are left out. Columns: `wins` (games won by the team with
    more attempts), `games` (games counted), `win_share` (wins / games, a
    fraction such as 0.519).
    """
    return _win_share(
        engine,
        season_start,
        # The home team had more attempts, or the away team did.
        home_ahead="fg3a_home > fg3a_away",
        away_ahead="fg3a_away > fg3a_home",
        extra_filter="fg3a_home <> fg3a_away",
    )


def better_shooting_win_share(engine: sqlalchemy.Engine, season_start: int = 2022) -> pd.DataFrame:
    """Question 3: how often the team with the higher three-point percentage won.

    One row for the season (regular season only). Three-point percentage is
    threes made / threes attempted; games where the two percentages are equal
    are left out. Columns: `wins` (games won by the better-shooting team),
    `games` (games counted), `win_share` (wins / games, a fraction such as 0.707).
    """
    # Compare made/attempted for both teams by cross-multiplying, which avoids
    # dividing by zero; games where either team took no threes are left out.
    return _win_share(
        engine,
        season_start,
        home_ahead="fg3m_home * fg3a_away > fg3m_away * fg3a_home",
        away_ahead="fg3m_away * fg3a_home > fg3m_home * fg3a_away",
        extra_filter="fg3a_home > 0 AND fg3a_away > 0 AND fg3m_home * fg3a_away <> fg3m_away * fg3a_home",
    )

def three_point_share(
    engine: sqlalchemy.Engine, first_season: int = 1985, last_season: int = 2022
) -> pd.DataFrame:
    """Share of shots that are threes, one row per season (question 1).

    Threes attempted by both teams ÷ all shots attempted by both teams, over
    regular-season games only (spec.md, Metric definitions). Seasons are named
    by their start year: 1985 is "1985-86".

    Columns: `season` ("1985-86") and `three_point_share` (0.038 for 3.8%).
    Every season from first_season to last_season has a row, oldest first; a
    season with no regular-season games on file (2012-13) keeps its row with an
    empty share, so the trend line shows it as a gap.
    """
    return read_sql(engine, THREE_POINT_SHARE_SQL, {"first": first_season, "last": last_season})


# Every season in the range (generate_series), joined to the seasons that have
# regular-season games, so a season with none keeps its row with an empty share.
THREE_POINT_SHARE_SQL = """
WITH seasons AS (
    SELECT generate_series(CAST(:first AS int), CAST(:last AS int)) AS year
),
shares AS (
    SELECT CAST(RIGHT(season_id, 4) AS int) AS year,
           SUM(fg3a_home + fg3a_away) / SUM(fga_home + fga_away) AS three_point_share
    FROM game
    WHERE season_type = 'Regular Season'
    GROUP BY 1
)
SELECT seasons.year || '-' || RIGHT(CAST(seasons.year + 1 AS text), 2) AS season,
       shares.three_point_share
FROM seasons
LEFT JOIN shares USING (year)
ORDER BY seasons.year
"""


def home_win_share(
    engine: sqlalchemy.Engine, first_season: int = 1985, last_season: int = 2022
) -> pd.DataFrame:
    """Share of games the home team won, one row per season (question 4).

    Games won by the home team ÷ all games, over regular-season games only
    (spec.md, Metric definitions). Seasons are named by their start year: 1985
    is "1985-86".

    Columns: `season` ("1985-86"), `games` (games counted), `home_wins` (games
    the home team won) and `home_win_share` (home_wins / games, 0.654 for
    65.4%). Every season from first_season to last_season has a row, oldest
    first; a season with no regular-season games on file (2012-13) keeps its
    row with empty values, so the trend line shows it as a gap.
    """
    return read_sql(engine, HOME_WIN_SHARE_SQL, {"first": first_season, "last": last_season})


def home_margin(engine: sqlalchemy.Engine, season_start: int = 2022) -> pd.DataFrame:
    """How many points playing at home is worth (question 5).

    The average of home points minus road points, over regular-season games
    only (spec.md, Metric definitions). One row for the season; `season_start`
    is the year the season starts, 2022 for 2022-23.

    Columns: `games` (games counted) and `home_margin` (average points, 2.5).
    """
    return read_sql(
        engine,
        """
        SELECT COUNT(*) AS games,
               AVG(pts_home - pts_away) AS home_margin
        FROM game
        WHERE season_type = 'Regular Season'
          AND RIGHT(season_id, 4) = :season
        """,
        {"season": str(season_start)},
    )


# Same season frame as the three-point share: every season in the range, so a
# season with no regular-season games (2012-13) keeps its row with empty values.
HOME_WIN_SHARE_SQL = """
WITH seasons AS (
    SELECT generate_series(CAST(:first AS int), CAST(:last AS int)) AS year
),
shares AS (
    SELECT CAST(RIGHT(season_id, 4) AS int) AS year,
           COUNT(*) AS games,
           COUNT(*) FILTER (WHERE wl_home = 'W') AS home_wins
    FROM game
    WHERE season_type = 'Regular Season'
    GROUP BY 1
)
SELECT seasons.year || '-' || RIGHT(CAST(seasons.year + 1 AS text), 2) AS season,
       shares.games,
       shares.home_wins,
       CAST(shares.home_wins AS float) / shares.games AS home_win_share
FROM seasons
LEFT JOIN shares USING (year)
ORDER BY seasons.year
"""


def referee_gaps(
    engine: sqlalchemy.Engine, first_season: int = 2018, last_season: int = 2022, min_games: int = 100
) -> pd.DataFrame:
    """How much referees differ, beside what luck alone would give (questions 9 and 10).

    Regular-season games from first_season to last_season (start years: 2018 is
    2018-19) that list exactly three officials; referees with at least
    `min_games` such games (spec.md, Metric definitions). For each measure, a
    game's value is compared with its season's average over those games.

    One row per measure, in this order: `fouls` (fouls per game, both teams),
    `points` (total points per game, both teams), `home_win_share` (home win
    counted as 100, otherwise 0, so the gaps are percentage points).

    Columns: `measure`, `referees` (referees counted), `gap` (standard
    deviation, across referees, of each referee's average difference from the
    season average) and `luck_gap` (the gap luck alone would give: square root
    of the variance of the single-game differences × the average across
    referees of 1 ÷ that referee's games). No referee is named or identified.
    """
    return read_sql(
        engine, REFEREE_GAPS_SQL, {"first": first_season, "last": last_season, "min_games": min_games}
    )


# Step by step: the games with exactly three officials; one row per game per
# measure; each game's difference from its season's average; each referee's
# average difference; then the spread across referees (gap) beside the spread
# that game-to-game noise alone would produce (luck_gap).
REFEREE_GAPS_SQL = """
WITH crew AS (
    -- One row per official per game, whatever repeats the table holds.
    SELECT DISTINCT game_id, official_id FROM officials
),
three_official_games AS (
    SELECT game_id FROM crew GROUP BY game_id HAVING COUNT(*) = 3
),
game_values AS (
    SELECT game.game_id, game.season_id, measures.measure, measures.position, measures.value
    FROM game
    JOIN three_official_games USING (game_id)
    CROSS JOIN LATERAL (
        VALUES ('fouls', 1, CAST(game.pf_home + game.pf_away AS float)),
               ('points', 2, CAST(game.pts_home + game.pts_away AS float)),
               ('home_win_share', 3, CASE WHEN game.wl_home = 'W' THEN 100.0 ELSE 0.0 END)
    ) AS measures (measure, position, value)
    WHERE game.season_type = 'Regular Season'
      AND CAST(RIGHT(game.season_id, 4) AS int) BETWEEN :first AND :last
),
game_diffs AS (
    SELECT game_id, measure, position,
           value - AVG(value) OVER (PARTITION BY measure, season_id) AS diff
    FROM game_values
),
referees AS (
    SELECT measure, official_id, AVG(diff) AS average_diff, COUNT(*) AS games
    FROM game_diffs
    JOIN crew USING (game_id)
    GROUP BY measure, official_id
    HAVING COUNT(*) >= :min_games
),
across_referees AS (
    SELECT measure,
           COUNT(*) AS referees,
           STDDEV_SAMP(average_diff) AS gap,
           AVG(1.0 / games) AS average_one_over_games
    FROM referees
    GROUP BY measure
),
game_noise AS (
    SELECT measure, MIN(position) AS position, VAR_SAMP(diff) AS diff_variance
    FROM game_diffs
    GROUP BY measure
)
SELECT measure,
       referees,
       gap,
       SQRT(diff_variance * CAST(average_one_over_games AS float)) AS luck_gap
FROM across_referees
JOIN game_noise USING (measure)
ORDER BY position
"""
