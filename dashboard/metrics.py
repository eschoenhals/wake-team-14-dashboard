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



def more_threes_win_share(engine: sqlalchemy.Engine, season_start: int = 2022) -> pd.DataFrame:
    """Question 2: how often the team that attempted more threes won.

    One row for the season (regular season only; `season_start` is the year the
    season starts, 2022 for 2022-23). Games where both teams attempted the same
    number of threes are left out. Columns: `wins` (games won by the team with
    more attempts), `games` (games counted), `win_share` (wins / games, a
    fraction such as 0.519).
    """
    raise NotImplementedError("Issue #10")


def better_shooting_win_share(engine: sqlalchemy.Engine, season_start: int = 2022) -> pd.DataFrame:
    """Question 3: how often the team with the higher three-point percentage won.

    One row for the season (regular season only). Three-point percentage is
    threes made / threes attempted; games where the two percentages are equal
    are left out. Columns: `wins` (games won by the better-shooting team),
    `games` (games counted), `win_share` (wins / games, a fraction such as 0.707).
    """
    raise NotImplementedError("Issue #10")
