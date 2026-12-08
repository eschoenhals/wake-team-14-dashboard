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


def rest_table(engine: sqlalchemy.Engine, season_start: int = 2022) -> pd.DataFrame:
    """The rest table behind questions 6 to 8: one row per team per game.

    Regular season only; `season_start` is the year the season starts (2022 for
    2022-23). Each game gives two rows, one for the home team and one for the
    road team. A team's first game of the season is left out, because there is
    no earlier game to measure rest from.

    Columns: `game_id`, `game_date`, `team_id`, `venue` ("road" or "home"),
    `margin` (the team's points minus its opponent's), and `back_to_back`
    (True when the team's previous game was the day before).
    """
    return read_sql(engine, REST_TABLE_SQL, {"season": str(season_start)})


# Two rows per game (home team, road team), then LAG finds each team's previous
# game date. A team's first game has no previous date and is dropped.
REST_TABLE_SQL = """
WITH team_games AS (
    SELECT game_id, game_date, team_id_home AS team_id, 'home' AS venue,
           pts_home - pts_away AS margin
    FROM game
    WHERE season_type = 'Regular Season' AND RIGHT(season_id, 4) = :season
    UNION ALL
    SELECT game_id, game_date, team_id_away, 'road', pts_away - pts_home
    FROM game
    WHERE season_type = 'Regular Season' AND RIGHT(season_id, 4) = :season
),
with_previous AS (
    SELECT *, LAG(game_date) OVER (PARTITION BY team_id ORDER BY game_date, game_id) AS previous_date
    FROM team_games
)
SELECT game_id, game_date, team_id, venue, margin,
       (game_date - previous_date = 1) AS back_to_back
FROM with_previous
WHERE previous_date IS NOT NULL
ORDER BY game_date, game_id, venue
"""


def back_to_back_cost(engine: sqlalchemy.Engine, season_start: int = 2022) -> pd.DataFrame:
    """Question 6: how many points a team loses on the second night of a back-to-back.

    Cost = average margin when rested minus average margin on the second night
    of a back-to-back, road games compared with road games and home games with
    home games (spec.md, Metric definitions). Regular season only.

    Two rows, road first then home. Columns: `venue` ("road" or "home"),
    `cost` (points, e.g. 3.2), `back_to_back_games` (team games counted on the
    second night, e.g. 238).
    """
    return read_sql(engine, BACK_TO_BACK_COST_SQL, {"season": str(season_start)})


# Reuses the rest table's query as a base, then averages in SQL: rested games
# (no game the day before) against back-to-back games, road and home separately.
BACK_TO_BACK_COST_SQL = f"""
WITH rest AS ({REST_TABLE_SQL})
SELECT venue,
       AVG(margin) FILTER (WHERE NOT back_to_back)
         - AVG(margin) FILTER (WHERE back_to_back) AS cost,
       COUNT(*) FILTER (WHERE back_to_back) AS back_to_back_games
FROM rest
GROUP BY venue
ORDER BY venue DESC
"""


def back_to_backs_per_team(
    engine: sqlalchemy.Engine, first_season: int = 1985, last_season: int = 2022
) -> pd.DataFrame:
    """How many back-to-backs a team plays per season, one row per season (question 8).

    Team games played the day after that team's previous game ÷ all team games
    × 82, over regular-season games only (spec.md, Metric definitions). Seasons
    are named by their start year: 1985 is "1985-86".

    Columns: `season` ("1985-86"), `team_games` (team games counted),
    `back_to_backs` (those played the day after the team's previous game) and
    `back_to_backs_per_team` (back_to_backs / team_games * 82, 22.2 for
    1985-86). Every season from first_season to last_season has a row, oldest
    first; a season with no regular-season games on file (2012-13) keeps its
    row with empty values, so the trend line shows it as a gap.
    """
    return read_sql(engine, BACK_TO_BACKS_PER_TEAM_SQL, {"first": first_season, "last": last_season})


# Two rows per game (home team, road team); LAG finds each team's previous game
# date within the season. A team's first game has no previous date, so it is not
# a back-to-back but stays in the denominator (every team game counts).
BACK_TO_BACKS_PER_TEAM_SQL = """
WITH seasons AS (
    SELECT generate_series(CAST(:first AS int), CAST(:last AS int)) AS year
),
team_games AS (
    SELECT CAST(RIGHT(season_id, 4) AS int) AS year, game_date, team_id_home AS team_id
    FROM game
    WHERE season_type = 'Regular Season'
    UNION ALL
    SELECT CAST(RIGHT(season_id, 4) AS int), game_date, team_id_away
    FROM game
    WHERE season_type = 'Regular Season'
),
with_previous AS (
    SELECT year, game_date - LAG(game_date) OVER (
               PARTITION BY year, team_id ORDER BY game_date
           ) AS days_since_last_game
    FROM team_games
),
by_season AS (
    SELECT year,
           COUNT(*) AS team_games,
           COUNT(*) FILTER (WHERE days_since_last_game = 1) AS back_to_backs
    FROM with_previous
    GROUP BY year
)
SELECT seasons.year || '-' || RIGHT(CAST(seasons.year + 1 AS text), 2) AS season,
       by_season.team_games,
       by_season.back_to_backs,
       by_season.back_to_backs::float / by_season.team_games * 82 AS back_to_backs_per_team
FROM seasons
LEFT JOIN by_season USING (year)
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


def back_to_back_drops(engine: sqlalchemy.Engine, season_start: int = 2022) -> pd.DataFrame:
    """Question 7: how shooting and scoring drop on the second night of a back-to-back.

    Shooting drop = shots made ÷ shots attempted when rested, minus the same on
    the second night of a back-to-back, in percentage points. Scoring drop =
    average points scored when rested minus average points scored on the
    second night. Road games are compared with road games and home games with
    home games; each team's first game of the season is left out (spec.md,
    Metric definitions). Regular season only.

    Two rows, road first then home. Columns: `venue` ("road" or "home"),
    `shooting_drop` (percentage points, e.g. 0.9), `scoring_drop` (points,
    e.g. 0.7), `back_to_back_games` (team games counted on the second night).
    """
    return read_sql(engine, BACK_TO_BACK_DROPS_SQL, {"season": str(season_start)})


# Starts from the rest table (#12), so "back-to-back" and "rested" mean exactly
# what they mean for the cost, then looks up each team's shots and points in
# that game. Made and attempted shots are added up before dividing.
BACK_TO_BACK_DROPS_SQL = f"""
WITH rest AS ({REST_TABLE_SQL}),
team_shooting AS (
    SELECT rest.venue, rest.back_to_back,
           CASE rest.venue WHEN 'home' THEN game.fgm_home ELSE game.fgm_away END AS fgm,
           CASE rest.venue WHEN 'home' THEN game.fga_home ELSE game.fga_away END AS fga,
           CASE rest.venue WHEN 'home' THEN game.pts_home ELSE game.pts_away END AS pts
    FROM rest
    JOIN game USING (game_id)
)
SELECT venue,
       100 * (CAST(SUM(fgm) FILTER (WHERE NOT back_to_back) AS float)
                / SUM(fga) FILTER (WHERE NOT back_to_back)
              - CAST(SUM(fgm) FILTER (WHERE back_to_back) AS float)
                / SUM(fga) FILTER (WHERE back_to_back)) AS shooting_drop,
       AVG(pts) FILTER (WHERE NOT back_to_back)
         - AVG(pts) FILTER (WHERE back_to_back) AS scoring_drop,
       COUNT(*) FILTER (WHERE back_to_back) AS back_to_back_games
FROM team_shooting
GROUP BY venue
ORDER BY venue DESC
"""


def fouls_per_game(
    engine: sqlalchemy.Engine, first_season: int = 1985, last_season: int = 2022
) -> pd.DataFrame:
    """Fouls called per game, one row per season (question 11).

    Average of fouls called on both teams, over regular-season games only
    (spec.md, Metric definitions). Seasons are named by their start year: 1985
    is "1985-86".

    Columns: `season` ("1985-86"), `games` (games counted) and
    `fouls_per_game` (home plus road fouls, averaged over the games). Every
    season from first_season to last_season has a row, oldest first; a season
    with no regular-season games on file (2012-13) keeps its row with empty
    values, so the trend line shows it as a gap.
    """
    return read_sql(engine, FOULS_PER_GAME_SQL, {"first": first_season, "last": last_season})


# Every season in the range (generate_series), joined to the seasons that have
# regular-season games, so a season with none keeps its row with empty values.
FOULS_PER_GAME_SQL = """
WITH seasons AS (
    SELECT generate_series(CAST(:first AS int), CAST(:last AS int)) AS year
),
by_season AS (
    SELECT CAST(RIGHT(season_id, 4) AS int) AS year,
           COUNT(*) AS games,
           AVG(pf_home + pf_away) AS fouls_per_game
    FROM game
    WHERE season_type = 'Regular Season'
    GROUP BY 1
)
SELECT seasons.year || '-' || RIGHT(CAST(seasons.year + 1 AS text), 2) AS season,
       by_season.games,
       by_season.fouls_per_game
FROM seasons
LEFT JOIN by_season USING (year)
ORDER BY seasons.year
"""


def change_since_1985(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """How much each of the four areas has changed since 1985-86 (question 11).

    (2022-23 value − 1985-86 value) ÷ 1985-86 value, built from the season rows
    of three_point_share, home_win_share, back_to_backs_per_team and
    fouls_per_game (spec.md, Metric definitions).

    Columns: `area` ("Three-point share", "Home win share", "Fouls per game",
    "Back-to-backs per team"), `first_value` (1985-86), `last_value` (2022-23)
    and `change` (0.931 for +931%). One row per area, in that order.
    """
    first, last = "1985-86", "2022-23"
    areas = [
        ("Three-point share", three_point_share(engine), "three_point_share"),
        ("Home win share", home_win_share(engine), "home_win_share"),
        ("Fouls per game", fouls_per_game(engine), "fouls_per_game"),
        ("Back-to-backs per team", back_to_backs_per_team(engine), "back_to_backs_per_team"),
    ]
    rows = []
    for area, seasons, column in areas:
        by_season = seasons.set_index("season")[column]
        first_value, last_value = float(by_season[first]), float(by_season[last])
        rows.append(
            {
                "area": area,
                "first_value": first_value,
                "last_value": last_value,
                "change": (last_value - first_value) / first_value,
            }
        )
    return pd.DataFrame(rows)
