"""Three-pointer: the share of shots that are threes, season by season (Issue #9).

The reconciliation test checks the screen's function against an independent
query that counts each team's shots separately and adds them up, instead of
reading both teams from one game row. The acceptance tests check AC-1 and
AC-6 in spec.md.
"""

import math

import pytest

from dashboard import charts, metrics
from tests.conftest import scalar

# Independent path: one row per team per game (home rows, then road rows),
# added up per season. The screen's function reads both teams from one game row.
TEAM_GAME_SHARE = """
WITH team_games AS (
    SELECT season_id, season_type, fg3a_home AS fg3a, fga_home AS fga FROM game
    UNION ALL
    SELECT season_id, season_type, fg3a_away, fga_away FROM game
)
SELECT SUM(fg3a) / SUM(fga)
FROM team_games
WHERE season_type = 'Regular Season' AND RIGHT(season_id, 4) = :year
"""

UNUSUAL = ["1998-99", "2011-12", "2019-20", "2020-21"]


def season_name(year: int) -> str:
    return f"{year}-{str(year + 1)[-2:]}"


def test_three_point_share_reconciles(engine):
    shares = metrics.three_point_share(engine)
    checked = 0
    for row in shares.dropna(subset=["three_point_share"]).itertuples():
        year = row.season[:4]
        expected = scalar(engine, TEAM_GAME_SHARE, {"year": year})
        assert row.three_point_share == pytest.approx(expected, abs=1e-9), row.season
        checked += 1
    assert checked == 37  # 1985-86 to 2022-23, less 2012-13


def test_ac1_three_point_share_1985_and_2022(engine):
    shares = metrics.three_point_share(engine)
    by_season = shares.set_index("season")["three_point_share"]
    assert charts.fmt(by_season["1985-86"], "percent") == "3.8%"
    assert charts.fmt(by_season["2022-23"], "percent") == "38.7%"


def test_ac6_unusual_seasons_flagged_2012_gap(engine):
    shares = metrics.three_point_share(engine)
    # Every season of the full range has a row, oldest first.
    assert list(shares["season"]) == [season_name(y) for y in range(1985, 2023)]

    # 2012-13 is a gap: its row is there with no value, and it is the only one.
    empty = shares[shares["three_point_share"].isna()]["season"].tolist()
    assert empty == ["2012-13"]
    assert math.isnan(shares.set_index("season").loc["2012-13", "three_point_share"])

    # On the trend, exactly the four unusual seasons carry a labeled marker.
    fig = charts.trend_line(shares, "season", "three_point_share", kind="percent")
    fig = charts.mark_unusual_seasons(fig, shares, "season", "three_point_share")
    markers = [t for t in fig.data if t.mode == "markers"]
    assert len(markers) == 1
    assert list(markers[0].x) == UNUSUAL
    labels = {a.text for a in fig.layout.annotations if a.x in UNUSUAL}
    assert labels == {"Shortened", "COVID"}
