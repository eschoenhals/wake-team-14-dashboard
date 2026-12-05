"""Numbers behind the animation samples.

Experiments only: this file is not the dashboard's data layer. The real one
is dashboard/metrics.py, built task by task with its tests. The formulas here
follow spec.md so the samples show the same figures the dashboard will.

Every function takes the database engine and returns plain lists and
dictionaries, ready to hand to a page as JSON. Nothing that identifies a
referee ever leaves this file.
"""

import numpy as np

from dashboard.metrics import read_sql

FIRST_SEASON, LAST_SEASON = 1985, 2022
UNUSUAL = {1998: "Shortened season", 2011: "Shortened season",
           2019: "COVID season", 2020: "COVID season"}

# One row per team per game, with the days since that team's previous game.
TEAM_GAMES = """
with tg as (
    select right(season_id, 4)::int as season, game_date, team_id_home as team,
           'home' as venue, pts_home - pts_away as margin, pts_home as pts,
           fgm_home as fgm, fga_home as fga
    from game where season_type = 'Regular Season'
    union all
    select right(season_id, 4)::int, game_date, team_id_away,
           'road', pts_away - pts_home, pts_away, fgm_away, fga_away
    from game where season_type = 'Regular Season'
), r as (
    select *, game_date - lag(game_date) over (
                  partition by season, team order by game_date) as days_since
    from tg
)
"""


def label(season: int) -> str:
    """1985 -> '1985-86'."""
    return f"{season}-{str(season + 1)[-2:]}"


def season_trends(engine) -> list[dict]:
    """One row per season: the four measures the Overview compares."""
    games = read_sql(engine, """
        select right(season_id, 4)::int as season,
               sum(fg3a_home + fg3a_away) / sum(fga_home + fga_away) * 100 as three_share,
               avg((wl_home = 'W')::int) * 100 as home_win,
               avg(pf_home + pf_away) as fouls,
               count(*) as games
        from game
        where season_type = 'Regular Season'
          and right(season_id, 4)::int between :first and :last
        group by 1 order by 1""", {"first": FIRST_SEASON, "last": LAST_SEASON})
    rest = read_sql(engine, TEAM_GAMES + """
        select season, sum((days_since = 1)::int)::float / count(*) * 82 as back_to_backs
        from r where season between :first and :last
        group by 1 order by 1""", {"first": FIRST_SEASON, "last": LAST_SEASON})
    df = games.merge(rest, on="season")
    rows = []
    for row in df.to_dict("records"):
        season = int(row["season"])
        rows.append({
            "season": season, "label": label(season), "note": UNUSUAL.get(season, ""),
            "three_share": float(row["three_share"]), "home_win": float(row["home_win"]),
            "fouls": float(row["fouls"]), "back_to_backs": float(row["back_to_backs"]),
            "games": int(row["games"]),
        })
    return rows


def threes_and_home_today(engine) -> dict:
    """2022-23: who wins when a team leans on the three, and the home margin."""
    row = read_sql(engine, """
        with g as (
            select wl_home = 'W' as home_won, fg3a_home, fg3a_away,
                   fg3m_home / nullif(fg3a_home, 0) as pct_home,
                   fg3m_away / nullif(fg3a_away, 0) as pct_away,
                   pts_home - pts_away as margin
            from game
            where season_type = 'Regular Season' and right(season_id, 4)::int = :last
        )
        select
          avg(((fg3a_home > fg3a_away) = home_won)::int)
              filter (where fg3a_home <> fg3a_away) * 100 as more_threes,
          count(*) filter (where fg3a_home <> fg3a_away) as more_threes_games,
          avg(((pct_home > pct_away) = home_won)::int)
              filter (where pct_home <> pct_away) * 100 as better_shooting,
          count(*) filter (where pct_home <> pct_away) as better_shooting_games,
          avg(margin) as home_margin, count(*) as games
        from g""", {"last": LAST_SEASON}).iloc[0]
    return {k: float(v) for k, v in row.items()}


def rest_today(engine) -> dict:
    """2022-23 team games, each team's first game left out.

    `dots` is one [margin, road?, back-to-back?] triple per team game, for the
    regrouping animation; `groups` holds the four averages it lands on.
    """
    df = read_sql(engine, TEAM_GAMES + """
        select venue, (days_since = 1) as b2b, margin, pts, fgm, fga
        from r where season = :last and days_since is not null""", {"last": LAST_SEASON})
    groups = {}
    for (venue, b2b), g in df.groupby(["venue", "b2b"]):
        groups[f"{venue}_{'b2b' if b2b else 'rested'}"] = {
            "games": int(len(g)), "margin": float(g["margin"].mean()),
            "points": float(g["pts"].mean()),
            "shooting": float(g["fgm"].sum() / g["fga"].sum() * 100),
        }
    cost = {}
    for venue in ("road", "home"):
        rested, tired = groups[f"{venue}_rested"], groups[f"{venue}_b2b"]
        cost[venue] = {
            "margin": rested["margin"] - tired["margin"],
            "shooting": rested["shooting"] - tired["shooting"],
            "points": rested["points"] - tired["points"],
            "b2b_games": tired["games"],
        }
    dots = [[int(m), int(v == "road"), int(b)]
            for m, v, b in zip(df["margin"], df["venue"], df["b2b"])]
    return {"dots": dots, "groups": groups, "cost": cost,
            "all_margin": float(df["margin"].mean())}


def referees(engine, shuffles: int = 12, seed: int = 14) -> dict:
    """2018-19 to 2022-23: how far referees differ, and how far luck alone goes.

    For each measure: one anonymous value per referee (their average
    difference from the season average), the spec's gap and luck-alone gap,
    and `shuffles` reruns in which the games are dealt to referees at random.
    Referees are returned in a random order with no names or IDs.
    """
    df = read_sql(engine, """
        with g as (
            select game_id, right(season_id, 4)::int as season,
                   pf_home + pf_away as fouls, pts_home + pts_away as points,
                   (wl_home = 'W')::int * 100.0 as home_win
            from game
            where season_type = 'Regular Season'
              and right(season_id, 4)::int between 2018 and 2022
        ), o as (
            select distinct game_id, official_id from officials
        ), three as (
            select game_id from o group by game_id having count(*) = 3
        ), d as (
            select game_id,
                   fouls - avg(fouls) over (partition by season) as fouls,
                   points - avg(points) over (partition by season) as points,
                   home_win - avg(home_win) over (partition by season) as home_win
            from g join three using (game_id)
        )
        select d.*, o.official_id from d join o using (game_id)""")
    games_per_ref = df.groupby("official_id")["game_id"].transform("count")
    kept = df[games_per_ref >= 100]
    rng = np.random.default_rng(seed)
    order = rng.permutation(kept["official_id"].nunique())  # hides who is who
    ref_index = kept["official_id"].astype("category").cat.codes.to_numpy()
    game_index = kept["game_id"].astype("category").cat.codes.to_numpy()
    n_refs, n_games = ref_index.max() + 1, game_index.max() + 1
    counts = np.bincount(ref_index, minlength=n_refs)

    out = {"referees": int(n_refs), "games": int(df["game_id"].nunique()), "measures": {}}
    for measure in ("fouls", "points", "home_win"):
        values = kept[measure].to_numpy(dtype=float)
        means = np.bincount(ref_index, weights=values, minlength=n_refs) / counts
        # Spread of a referee's single games around the season average (zero
        # here, because the values are already differences from it).
        variances = np.bincount(ref_index, weights=values ** 2, minlength=n_refs) / counts
        # One value per game, so a shuffle can deal the games out again.
        per_game = np.zeros(n_games)
        per_game[game_index] = values
        runs = []
        for _ in range(shuffles):
            dealt = rng.permutation(per_game)[game_index]
            runs.append(np.bincount(ref_index, weights=dealt, minlength=n_refs) / counts)
        out["measures"][measure] = {
            "real": [round(float(v), 3) for v in means[order]],
            "shuffles": [[round(float(v), 3) for v in run[order]] for run in runs],
            "gap": float(means.std(ddof=1)),
            "luck": float(np.sqrt((variances / counts).mean())),
            "shuffle_gap": float(np.mean([run.std(ddof=1) for run in runs])),
        }
    return out


def playoffs(engine) -> dict:
    """2013-14 to 2022-23: seven measures, regular season beside playoffs."""
    df = read_sql(engine, """
        with g as (
            select season_type, right(season_id, 4)::int as season,
                   wl_home = 'W' as home_won, fg3a_home, fg3a_away, fga_home, fga_away,
                   fg3m_home / nullif(fg3a_home, 0) as pct_home,
                   fg3m_away / nullif(fg3a_away, 0) as pct_away,
                   pts_home, pts_away, pf_home, pf_away
            from game
            where season_type in ('Regular Season', 'Playoffs')
              and right(season_id, 4)::int between 2013 and 2022
        )
        select season_type,
          sum(fg3a_home + fg3a_away) / sum(fga_home + fga_away) * 100 as three_share,
          avg(((fg3a_home > fg3a_away) = home_won)::int)
              filter (where fg3a_home <> fg3a_away) * 100 as more_threes,
          avg(((pct_home > pct_away) = home_won)::int)
              filter (where pct_home <> pct_away) * 100 as better_shooting,
          avg(home_won::int) * 100 as home_win,
          avg(pts_home - pts_away) as home_margin,
          avg(pf_home + pf_away) as fouls,
          avg(pts_home + pts_away) as total_points,
          count(*) as games,
          count(*) filter (where season in (2019, 2020)) as covid_games
        from g group by 1""")
    by_type = {row["season_type"]: {k: float(v) for k, v in row.items() if k != "season_type"}
               for row in df.to_dict("records")}
    return {"regular": by_type["Regular Season"], "playoffs": by_type["Playoffs"]}


def shot_zones(engine) -> list[dict]:
    """Points per game (both teams) by where they were scored, each regular season.

    Paint points come from other_stats (1996-97 on, about nine games in ten).
    Mid-range is not recorded; it is the rest of the two-point points:
    2 x (field goals made - threes made) - paint points.
    """
    df = read_sql(engine, """
        select right(g.season_id, 4)::int as season, count(*) as games,
          avg(os.pts_paint_home + os.pts_paint_away) as paint,
          avg(2 * (g.fgm_home - g.fg3m_home + g.fgm_away - g.fg3m_away)
              - (os.pts_paint_home + os.pts_paint_away)) as mid,
          avg(3 * (g.fg3m_home + g.fg3m_away)) as three,
          avg(g.ftm_home + g.ftm_away) as ft,
          avg(g.pts_home + g.pts_away) as total
        from game g
        join (select distinct on (game_id) game_id, pts_paint_home, pts_paint_away
              from other_stats) os using (game_id)
        where g.season_type = 'Regular Season'
          and os.pts_paint_home is not null and os.pts_paint_away is not null
          and right(g.season_id, 4)::int between 1996 and :last
        group by 1 order by 1""", {"last": LAST_SEASON})
    rows = []
    for r in df.to_dict("records"):
        season = int(r["season"])
        rows.append({"season": season, "label": label(season), "games": int(r["games"]),
                     **{k: round(float(r[k]), 2) for k in ("paint", "mid", "three", "ft", "total")},
                     "note": UNUSUAL.get(season, "")})
    return rows


def everything(engine) -> dict:
    """All the samples' numbers in one dictionary."""
    return {
        "zones": shot_zones(engine),
        "trends": season_trends(engine),
        "today": threes_and_home_today(engine),
        "rest": rest_today(engine),
        "referees": referees(engine),
        "playoffs": playoffs(engine),
    }
