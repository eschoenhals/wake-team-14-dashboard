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
