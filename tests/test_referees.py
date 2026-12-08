"""Referees: how much referees differ, beside what luck alone gives (Issue #15).

The reconciliation test checks the screen's function against an independent
path: it pulls the plain game and official rows and does every step (three
officials, season averages, each referee's average, the two gaps) in pandas,
where the screen's function does them in SQL. The acceptance tests check
AC-11 and AC-12 in spec.md.
"""

import math

import pytest

from dashboard import charts, metrics

# Independent path: plain rows, one per official per game, no aggregation.
OFFICIAL_GAME_ROWS = """
SELECT g.game_id,
       RIGHT(g.season_id, 4) AS year,
       g.pf_home + g.pf_away AS fouls,
       g.pts_home + g.pts_away AS points,
       CASE WHEN g.wl_home = 'W' THEN 100 ELSE 0 END AS home_win_share,
       o.official_id
FROM game AS g
JOIN officials AS o ON o.game_id = g.game_id
WHERE g.season_type = 'Regular Season'
  AND RIGHT(g.season_id, 4) BETWEEN '2018' AND '2022'
"""

MEASURES = ["fouls", "points", "home_win_share"]


def gaps_in_pandas(engine) -> dict:
    """measure -> (referees, gap, luck_gap), worked out step by step in pandas."""
    rows = metrics.read_sql(engine, OFFICIAL_GAME_ROWS).drop_duplicates(["game_id", "official_id"])
    crew_size = rows.groupby("game_id")["official_id"].transform("nunique")
    rows = rows[crew_size == 3]
    games = rows.drop_duplicates("game_id")
    assert len(games) == 5292  # spec.md, Coverage

    result = {}
    for measure in MEASURES:
        season_average = games.groupby("year")[measure].mean()
        game_diff = games[measure].astype(float) - games["year"].map(season_average)
        row_diff = rows[measure].astype(float) - rows["year"].map(season_average)
        per_referee = row_diff.groupby(rows["official_id"]).agg(["mean", "count"])
        per_referee = per_referee[per_referee["count"] >= 100]
        gap = per_referee["mean"].std(ddof=1)
        luck_gap = math.sqrt(game_diff.var(ddof=1) * (1 / per_referee["count"]).mean())
        result[measure] = (len(per_referee), gap, luck_gap)
    return result


def test_referee_gaps_reconcile(engine):
    gaps = metrics.referee_gaps(engine)
    assert list(gaps["measure"]) == MEASURES
    expected = gaps_in_pandas(engine)
    for row in gaps.itertuples():
        referees, gap, luck_gap = expected[row.measure]
        assert row.referees == referees, row.measure
        assert row.gap == pytest.approx(gap, abs=1e-9), row.measure
        assert row.luck_gap == pytest.approx(luck_gap, abs=1e-9), row.measure


def test_ac11_gap_fouls_and_points(engine):
    gaps = metrics.referee_gaps(engine).set_index("measure")
    assert charts.fmt(gaps.loc["fouls", "gap"], "decimal2") == "0.90"
    assert charts.fmt(gaps.loc["fouls", "luck_gap"], "decimal2") == "0.47"
    assert charts.fmt(gaps.loc["points", "gap"], "decimal2") == "1.48"
    assert charts.fmt(gaps.loc["points", "luck_gap"], "decimal2") == "1.39"
    assert gaps.loc["fouls", "referees"] == 69
    assert gaps.loc["points", "referees"] == 69


def test_ac12_gap_home_win_share(engine):
    gaps = metrics.referee_gaps(engine).set_index("measure")
    assert charts.fmt(gaps.loc["home_win_share", "gap"], "decimal") == "3.8"
    assert charts.fmt(gaps.loc["home_win_share", "luck_gap"], "decimal") == "3.5"
