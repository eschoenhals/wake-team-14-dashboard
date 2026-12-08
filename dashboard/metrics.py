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
