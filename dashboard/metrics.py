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


# Who was ahead on threes, written once for questions 2, 3 and 12. Each rule is
# (home team ahead, away team ahead, games that have a leader). Fixed SQL only.
MORE_THREES = (
    "fg3a_home > fg3a_away",
    "fg3a_away > fg3a_home",
    "fg3a_home <> fg3a_away",
)
# Compares made/attempted by cross-multiplying, which avoids dividing by zero;
# games where either team took no threes are left out.
BETTER_SHOOTING = (
    "fg3m_home * fg3a_away > fg3m_away * fg3a_home",
    "fg3m_away * fg3a_home > fg3m_home * fg3a_away",
    "fg3a_home > 0 AND fg3a_away > 0 AND fg3m_home * fg3a_away <> fg3m_away * fg3a_home",
)


def _leader_won(home_ahead: str, away_ahead: str) -> str:
    """SQL condition: the team that was ahead also won the game."""
    return f"(wl_home = 'W' AND {home_ahead}) OR (wl_home = 'L' AND {away_ahead})"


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
            SELECT {_leader_won(home_ahead, away_ahead)} AS won_by_leader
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
    return _win_share(engine, season_start, *MORE_THREES)


def better_shooting_win_share(engine: sqlalchemy.Engine, season_start: int = 2022) -> pd.DataFrame:
    """Question 3: how often the team with the higher three-point percentage won.

    One row for the season (regular season only). Three-point percentage is
    threes made / threes attempted; games where the two percentages are equal
    are left out. Columns: `wins` (games won by the better-shooting team),
    `games` (games counted), `win_share` (wins / games, a fraction such as 0.707).
    """
    return _win_share(engine, season_start, *BETTER_SHOOTING)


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


def playoff_comparison(
    engine: sqlalchemy.Engine, first_season: int = 2013, last_season: int = 2022
) -> pd.DataFrame:
    """The playoffs beside the regular season (question 12).

    Each measure is calculated over all the seasons' games together, never
    adding the two season types (spec.md, Metric definitions). Seasons are
    named by their start year: 2013 is 2013-14.

    Two rows, "Regular Season" then "Playoffs". Columns: `season_type`,
    `games`, `covid_games` (games from 2019-20 and 2020-21),
    `three_point_share`, `more_threes_win_share`, `better_shooting_win_share`,
    `home_win_share` (shares are fractions, 0.339 for 33.9%), `home_margin`,
    `fouls_per_game` and `points_per_game` (both teams together).
    """
    return read_sql(engine, PLAYOFF_COMPARISON_SQL, {"first": first_season, "last": last_season})


def _win_share_column(home_ahead: str, away_ahead: str, has_leader: str) -> str:
    """SQL for the share of games with a leader that the leader won."""
    return f"""AVG(CASE WHEN {_leader_won(home_ahead, away_ahead)} THEN 1.0 ELSE 0 END)
           FILTER (WHERE wl_home IN ('W', 'L') AND {has_leader})"""


# One pass over the games, grouped by season type. Win shares skip any game
# with no recorded winner.
PLAYOFF_COMPARISON_SQL = f"""
SELECT season_type,
       COUNT(*) AS games,
       COUNT(*) FILTER (WHERE RIGHT(season_id, 4) IN ('2019', '2020')) AS covid_games,
       CAST(SUM(fg3a_home + fg3a_away) AS float) / SUM(fga_home + fga_away) AS three_point_share,
       {_win_share_column(*MORE_THREES)} AS more_threes_win_share,
       {_win_share_column(*BETTER_SHOOTING)} AS better_shooting_win_share,
       AVG(CASE WHEN wl_home = 'W' THEN 1.0 ELSE 0 END)
           FILTER (WHERE wl_home IN ('W', 'L')) AS home_win_share,
       AVG(pts_home - pts_away) AS home_margin,
       AVG(pf_home + pf_away) AS fouls_per_game,
       AVG(pts_home + pts_away) AS points_per_game
FROM game
WHERE season_type IN ('Regular Season', 'Playoffs')
  AND CAST(RIGHT(season_id, 4) AS int) BETWEEN :first AND :last
GROUP BY season_type
ORDER BY season_type DESC  -- "Regular Season" before "Playoffs"
"""
