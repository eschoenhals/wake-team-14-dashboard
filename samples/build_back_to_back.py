"""Build the numbers behind sample 15 (the second night of a back-to-back).

Reads the NBA platform database (a local DuckDB file, opened read-only) and
writes samples/data/back_to_back.json, which the sample page loads. The page
never touches the database itself.

Run from the project folder:

    python -m samples.build_back_to_back

Regular seasons 1996-97 to 2025-26. A team is on the second night of a
back-to-back when it also played the day before. Three questions:

1. What does the second night cost a team? Each game's home margin is set
   against what the two teams' season scoring margins and the season's home
   advantage lead one to expect. The cost is how far a team on its second
   night falls short of that against an opponent who is not on its second
   night, compared with games where neither is. It is also split by where the
   team played the night before and where it plays now.
2. Who still plays it? Of the regulars (24 or more minutes a game, at least 10
   games) who played a team's first night, the share who also played the
   second; the season's thirty top scorers (most points a game, at least 20
   games, as in sample 14) apart from the other regulars.
3. What does it do to a regular? The same player in the same season at the
   same kind of venue (home or away): second nights against games after one
   day off. And how often an absence of 3 or more, or 10 or more, team games
   begins right after the game: the database records no injuries, so a long
   absence that begins after a game stands in for one.

Checks, each of which stops the build:

- every season has as many games as core.games, and two team-games a game;
- the second nights counted here equal a separate count made in the database;
- "played the second night" counted two ways (the player's next game is the
  team's next game, or he has a box-score line in the team's next game) agree;
- for every player with one team all season, the team games before his first
  game, the games he played and the games he missed after them add up to the
  team's season.
"""

import json
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from samples.build_shot_mountain import DEFAULT_DB, label

OUT = Path(__file__).parent / "data" / "back_to_back.json"
STARS, STAR_MIN_GAMES = 30, 20       # the season's thirty top scorers, as in sample 14
REG_MIN, REG_GAMES = 24, 10          # a regular: 24+ minutes a game over at least 10 games
PERF_GAMES = 41                      # for the performance comparison, a full half-season of games
LONG = (3, 10)                       # absences that begin right after a game: 3+ and 10+ team games
ERAS = [("1996-97 to 2005-06", 1997, 2006), ("2006-07 to 2015-16", 2007, 2016),
        ("2016-17 to 2025-26", 2017, 2026), ("All thirty seasons", 1997, 2026)]
DRAWS, SEED = 300, 14

SCHEDULE = """with ts as (
  select season_end_year y, team_id, game_id, game_date, is_home,
         row_number() over w as gnum, count(*) over (partition by season_end_year, team_id) as total,
         date_diff('day', lag(game_date) over w, game_date) as team_rest,
         lag(is_home) over w as prev_home
  from marts.team_game where season_type = 'regular'
  window w as (partition by season_end_year, team_id order by game_date))"""


def read(db_path: str):
    con = duckdb.connect(db_path, read_only=True)
    games = con.execute(SCHEDULE + """,
      net as (select season_end_year y, team_id, avg(pts - opponent_pts) as net
              from marts.team_game where season_type = 'regular' group by 1, 2)
      select g.season_end_year y, g.home_score - g.away_score as margin,
             h.team_rest = 1 as hb, a.team_rest = 1 as ab, h.prev_home as h_prev_home, a.prev_home as a_prev_home,
             nh.net - na.net as strength
      from core.games g
      join ts h on h.game_id = g.game_id and h.team_id = g.home_team_id
      join ts a on a.game_id = g.game_id and a.team_id = g.away_team_id
      join net nh on nh.y = g.season_end_year and nh.team_id = g.home_team_id
      join net na on na.y = g.season_end_year and na.team_id = g.away_team_id
      where g.season_type = 'regular'""").df()
    players = con.execute(SCHEDULE + """
      select p.season_end_year y, p.player_id, p.team_id, p.game_id, p.game_date, p.is_home, p.min, p.pts, p.fga, p.fta,
             p.reb, p.ast, p.tov, p.plus_minus, t.gnum, t.total,
             date_diff('day', lag(p.game_date) over w, p.game_date) as rest,
             lead(p.team_id) over w as next_team, lead(t.gnum) over w as next_gnum
      from marts.player_game p
      join ts t on t.y = p.season_end_year and t.team_id = p.team_id and t.game_id = p.game_id
      where p.season_type = 'regular'
      window w as (partition by p.season_end_year, p.player_id order by p.game_date)""").df()
    team_games = con.execute(SCHEDULE + " select y, team_id, gnum, team_rest from ts").df()
    expected = dict(con.execute("select season_end_year, count(*) from core.games where season_type = 'regular' group by 1").fetchall())
    second_nights = dict(con.execute("""
        select y, count(*) from (
            select season_end_year as y,
                   date_diff('day', lag(game_date::date) over (partition by season_end_year, team_id order by game_date),
                             game_date::date) as gap
            from marts.team_game where season_type = 'regular') where gap = 1 group by 1""").fetchall())
    teams = dict(con.execute("select season_end_year, count(distinct team_id) from marts.team_game "
                             "where season_type = 'regular' group by 1").fetchall())
    con.close()
    return games, players, team_games, expected, second_nights, teams


def costs(d: pd.DataFrame) -> np.ndarray:
    """Points a team on its second night falls short against a rested opponent, one value a game,
    measured from the average game where neither team is on its second night."""
    base = d.loc[~d.hb & ~d.ab, "resid"].mean()
    return np.concatenate([d.loc[d.hb & ~d.ab, "resid"].values - base,
                           -(d.loc[~d.hb & d.ab, "resid"].values - base)])


def summary(v: np.ndarray) -> dict:
    return {"cost": round(float(v.mean()), 3), "se": round(float(v.std(ddof=1) / np.sqrt(len(v))), 3), "n": int(len(v))}


def build(db_path: str) -> dict:
    games, p, team_games, expected, second_nights, teams = read(db_path)
    years = sorted(int(y) for y in games["y"].unique())

    # ---- Checks on the schedule
    got = games.groupby("y").size().to_dict()
    if got != expected:
        raise SystemExit("Games per season differ from core.games.")
    if len(team_games) != 2 * len(games):
        raise SystemExit("There should be two team-games for every game.")
    mine = team_games[team_games["team_rest"] == 1].groupby("y").size().to_dict()
    if mine != {int(k): int(v) for k, v in second_nights.items()}:
        raise SystemExit("Second nights: the count here differs from the count made in the database.")
    print(f"{len(games):,} games; {sum(mine.values()):,} team second nights, equal to the database's count in every season.")

    # ---- 1. What the second night costs a team
    games["resid"] = games["margin"] - games["strength"] - games.groupby("y")["margin"].transform("mean")
    out = {"seasons": [label(y - 1) for y in years], "stars": STARS, "reg_min": REG_MIN, "reg_games": REG_GAMES,
           "season": [], "eras": []}
    for y in years:
        d = games[games["y"] == y]
        v = costs(d)
        tired_won = (np.sum(d.loc[d.hb & ~d.ab, "margin"] > 0) + np.sum(d.loc[~d.hb & d.ab, "margin"] < 0)) / len(v)
        out["season"].append({"games": int(len(d)), "second": int(mine[y]), "per_team": round(mine[y] / teams[y], 1),
                              **summary(v), "won": round(float(tired_won), 4),
                              "both": int((d.hb & d.ab).sum())})
    # where the team played the night before, and where it plays now
    trips = {}
    for name, lo, hi in ERAS:
        d = games[(games["y"] >= lo) & (games["y"] <= hi)]
        base = d.loc[~d.hb & ~d.ab, "resid"].mean()
        home, away = d[d.hb & ~d.ab], d[~d.hb & d.ab]
        legs = {"home_home": home.loc[home["h_prev_home"] == True, "resid"] - base,
                "away_home": home.loc[home["h_prev_home"] == False, "resid"] - base,
                "home_away": -(away.loc[away["a_prev_home"] == True, "resid"] - base),
                "away_away": -(away.loc[away["a_prev_home"] == False, "resid"] - base)}
        trips[name] = {k: summary(v.values) for k, v in legs.items()}
        groups = {}
        for k, m in (("neither", ~d.hb & ~d.ab), ("home", d.hb & ~d.ab), ("away", ~d.hb & d.ab), ("both", d.hb & d.ab)):
            x = d[m]
            groups[k] = {"n": int(len(x)), "home_won": round(float((x["margin"] > 0).mean()), 4),
                         "margin": round(float(x["margin"].mean()), 2), "against_expected": round(float(x["resid"].mean()), 2)}
        out["eras"].append({"name": name, "from": lo, "to": hi, **summary(costs(d)), "groups": groups, "trips": trips[name]})
        print(f"[{name}] cost {out['eras'][-1]['cost']:+.2f} (se {out['eras'][-1]['se']:.2f}); by trip: "
              + ", ".join(f"{k} {v['cost']:+.2f} (n={v['n']:,})" for k, v in trips[name].items()))

    # ---- Players: who is a regular, who is a top scorer
    s = p.groupby(["y", "player_id"]).agg(gp=("min", "size"), mpg=("min", "mean"), pts=("pts", "sum")).reset_index()
    s["ppg"] = s["pts"] / s["gp"]
    s["star"] = False
    for y in years:
        top = s[(s["y"] == y) & (s["gp"] >= STAR_MIN_GAMES)].sort_values(["ppg", "player_id"], ascending=[False, True]).head(STARS)
        s.loc[top.index, "star"] = True
    p = p.merge(s[["y", "player_id", "gp", "mpg", "star"]], on=["y", "player_id"])
    p["regular"] = (p["mpg"] >= REG_MIN) & (p["gp"] >= REG_GAMES)

    # ---- Check: the games of every player with one team add up to the team's season
    nt = p["next_team"].astype("float64").to_numpy()
    ng = p["next_gnum"].astype("float64").to_numpy()
    p["missed_after"] = np.where(np.isnan(nt), p["total"] - p["gnum"],
                                 np.where(nt == p["team_id"].to_numpy(), ng - p["gnum"] - 1, np.nan))
    one = p.groupby(["y", "player_id"])["team_id"].transform("nunique") == 1
    chk = p[one].groupby(["y", "player_id"]).agg(first=("gnum", "min"), played=("gnum", "size"),
                                                  missed=("missed_after", "sum"), total=("total", "first"))
    bad = chk[chk["first"] - 1 + chk["played"] + chk["missed"] != chk["total"]]
    if len(bad):
        raise SystemExit(f"{len(bad)} one-team player-seasons do not add up to the team's season.")
    print(f"{len(chk):,} one-team player-seasons: games before, played and missed add up to the team's season.")

    # ---- 2. Who still plays the second night
    second = team_games[team_games["team_rest"] == 1][["y", "team_id", "gnum"]].assign(gnum=lambda t: t["gnum"] - 1)
    first = p[p["regular"]].merge(second, on=["y", "team_id", "gnum"])          # he played the team's first night
    first["played_next"] = (first["next_team"].astype("float64").to_numpy() == first["team_id"].to_numpy()) & \
                           (first["next_gnum"].astype("float64").to_numpy() == first["gnum"].to_numpy() + 1)
    lines = p[["y", "player_id", "team_id", "gnum"]].assign(gnum=lambda t: t["gnum"] - 1, there=True)
    other_way = first.merge(lines, on=["y", "player_id", "team_id", "gnum"], how="left")["there"].fillna(False).astype(bool)
    if int(other_way.sum()) != int(first["played_next"].sum()):
        raise SystemExit("Played the second night: the two ways of counting disagree.")
    print(f"Regulars' first nights: {len(first):,}; played the second night counted two ways: {int(first['played_next'].sum()):,} both times.")
    for k, y in enumerate(years):
        d = first[first["y"] == y]
        for key, m in (("star", d["star"]), ("other", ~d["star"])):
            out["season"][k][key + "_first"] = int(m.sum())
            out["season"][k][key + "_played"] = int(d.loc[m, "played_next"].sum())

    # ---- 3a. The same player, same season, same venue: second nights against one day off
    rng = np.random.default_rng(SEED)
    reg = p[(p["gp"] >= PERF_GAMES) & (p["mpg"] >= REG_MIN) & p["rest"].isin([1, 2])].copy()
    reg["b"] = reg["rest"] == 1
    cols = ["min", "pts", "fga", "fta", "reb", "ast", "tov", "plus_minus"]
    a = reg.groupby(["y", "player_id", "is_home", "b"])[cols].sum()
    a["n"] = reg.groupby(["y", "player_id", "is_home", "b"]).size()
    a = a.reset_index()
    on, off = a[a["b"]].set_index(["y", "player_id", "is_home"]), a[~a["b"]].set_index(["y", "player_id", "is_home"])
    both = on.index.intersection(off.index)
    on, off = on.loc[both], off.loc[both]

    def measures(x):
        return pd.DataFrame({"minutes": x["min"] / x["n"], "pts": x["pts"] / x["n"],
                             "ts": x["pts"] / (2 * (x["fga"] + 0.44 * x["fta"])), "reb36": 36 * x["reb"] / x["min"],
                             "ast36": 36 * x["ast"] / x["min"], "tov36": 36 * x["tov"] / x["min"], "pm": x["plus_minus"] / x["n"]})
    mo, mf = measures(on), measures(off)
    w = (on["n"] * off["n"] / (on["n"] + off["n"])).values           # each player-venue weighted by how much it can tell
    codes = pd.factorize(pd.MultiIndex.from_arrays([both.get_level_values(0), both.get_level_values(1)]))[0]
    yrs = both.get_level_values(0)
    for era in out["eras"]:
        m = (yrs >= era["from"]) & (yrs <= era["to"])
        perf = {"player_seasons": int(len(np.unique(codes[m]))), "games": int(on["n"].values[m].sum())}
        for c in mo.columns:
            dv, base = (mo[c] - mf[c]).values[m], mf[c].values[m]
            ok = ~np.isnan(dv)
            dv, base, wv, cv = dv[ok], base[ok], w[m][ok], codes[m][ok]
            u, inv = np.unique(cv, return_inverse=True)
            num, den = np.bincount(inv, dv * wv), np.bincount(inv, wv)
            draws = rng.integers(0, len(u), size=(DRAWS, len(u)))
            perf[c] = {"base": round(float(np.sum(base * wv) / np.sum(wv)), 4), "diff": round(float(np.sum(dv * wv) / np.sum(wv)), 4),
                       "se": round(float((num[draws].sum(1) / den[draws].sum(1)).std()), 4)}
        era["perf"] = perf
        print(f"[{era['name']}] same player: " + ", ".join(f"{c} {perf[c]['diff']:+.3f} (se {perf[c]['se']:.3f})" for c in mo.columns))

    # ---- 3b. Long absences that begin right after a game
    q = p[p["regular"] & p["missed_after"].notna() & p["rest"].notna()].copy()
    q["left"] = q["total"] - q["gnum"]
    q["kind"] = pd.cut(q["rest"], [0, 1, 2, 400], labels=["second", "one", "more"])
    for era in out["eras"]:
        d0 = q[(q["y"] >= era["from"]) & (q["y"] <= era["to"])]
        era["after"] = {}
        for n in LONG:
            d = d0[d0["left"] >= n]
            r = {k: {"games": int(len(x)), "began": int((x["missed_after"] >= n).sum())}
                 for k, x in d.groupby("kind", observed=True)}
            b, o = r["second"], r["one"]
            ratio = (b["began"] / b["games"]) / (o["began"] / o["games"])
            se = np.sqrt(1 / b["began"] - 1 / b["games"] + 1 / o["began"] - 1 / o["games"])
            era["after"][str(n)] = {**r, "ratio": round(float(ratio), 3),
                                    "lo": round(float(ratio * np.exp(-1.96 * se)), 3), "hi": round(float(ratio * np.exp(1.96 * se)), 3)}
        print(f"[{era['name']}] absences after a game, second night against one day off: "
              + ", ".join(f"{n}+ ratio {era['after'][str(n)]['ratio']:.2f} ({era['after'][str(n)]['lo']:.2f}-{era['after'][str(n)]['hi']:.2f})"
                          for n in LONG))

    for k, y in enumerate(years):
        x = out["season"][k]
        print(f"{label(y - 1)}: {x['per_team']} second nights a team; cost {x['cost']:+.2f} (se {x['se']:.2f}, n={x['n']:,}); "
              f"tired team won {x['won']:.1%}; played the second night: top {STARS} {x['star_played'] / x['star_first']:.1%} "
              f"of {x['star_first']:,}, other regulars {x['other_played'] / x['other_first']:.1%} of {x['other_first']:,}")
    return out


if __name__ == "__main__":
    data = build(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DB)
    OUT.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {OUT.name}: {len(data['seasons'])} seasons, {OUT.stat().st_size / 1024:.0f} KB")
