"""Build the numbers behind sample 13 (how big a lead is safe).

Reads the NBA platform database (a local DuckDB file, opened read-only) and
writes samples/data/lead_safety.json, which the sample page loads. The page
never touches the database itself.

Run from the project folder:

    python -m samples.build_lead_safety

What is counted. Every regular-season game from 1996-97 to 2025-26 is looked
at once a minute, from 47 minutes left in regulation to 1 minute left: the
score at that moment is the running score of the last play-by-play event at or
before it. If one team leads, that is one observation: the size of the lead,
the minutes left, and whether the leader went on to win the game (overtime
included). Tied moments are left out.

The curve. For each season one number, the spread, is fitted to those
observations: the share of leaders who win is taken to be

    Phi( lead / (spread x square root of minutes left) )

where Phi is the normal curve. The spread is how far the gap between two teams
typically moves in one minute, in points. A lead is "90% safe" at
1.2816 x spread x square root of minutes left. The fit is by maximum
likelihood on a grid of 0.01, refined by a parabola. Its uncertainty comes from
drawing the season's games again at random, with replacement, 300 times.

Checks, each of which stops the build:

- every game has all 47 moments, and each season has as many games as
  core.games;
- the last running score of every game equals the final score in core.games,
  except the games listed in core.known_gaps;
- over all seasons, in each band of the curve (50-60%, ..., 99-100%), the
  share of leaders who won is within 1 percentage point of what the curve says.
"""

import json
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from samples.build_shot_mountain import DEFAULT_DB, label

OUT = Path(__file__).parent / "data" / "lead_safety.json"
MINUTES = list(range(47, 0, -1))     # minutes left, in the order of play
MAX_LEAD = 30                        # rows on the page; larger leads are fitted but not drawn
GRID = np.round(np.arange(1.80, 3.401, 0.01), 2)
DRAWS = 300
SEED = 14
BANDS = [0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99, 1.0]
Z90 = 1.2815515655446004


def phi(z: np.ndarray) -> np.ndarray:
    """The normal curve's share below z, for z >= 0 (Abramowitz and Stegun 26.2.17, good to 0.0000001)."""
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 1.0 - np.exp(-0.5 * z * z) / np.sqrt(2 * np.pi) * poly


def win_share(lead, mins, spread):
    return np.clip(phi(lead / (spread * np.sqrt(mins))), 1e-6, 1 - 1e-6)


def read(db_path: str) -> pd.DataFrame:
    con = duckdb.connect(db_path, read_only=True)
    df = con.execute("""
        with games as (select game_id, season_end_year as y, home_score > away_score as home_won,
                              home_score - away_score as final
                       from core.games where season_type = 'regular'),
        -- one score a second: the last event of that second
        ev as (select e.game_id, e.secs_elapsed_game as s, arg_max(e.home_score - e.away_score, e.event_seq) as margin
               from core.events e join games using (game_id) group by 1, 2),
        marks as (select game_id, y, home_won, final, m from games, (select unnest(range(60, 2880, 60)) as m)),
        last as (select game_id, arg_max(margin, s) as last_margin from ev group by 1)
        select k.y, k.game_id, (2880 - k.m) // 60 as mins, e.margin, k.home_won, k.final, l.last_margin
        from marks k asof join ev e on k.game_id = e.game_id and k.m >= e.s
        join last l on l.game_id = k.game_id""").df()
    expected = dict(con.execute("select season_end_year, count(*) from core.games where season_type = 'regular' group by 1").fetchall())
    gaps = {r[0] for r in con.execute("select game_id from core.known_gaps where season_type = 'regular'").fetchall()}
    con.close()

    per_game = df.groupby("game_id").agg(y=("y", "first"), marks=("mins", "size"), final=("final", "first"), last=("last_margin", "first"))
    if (per_game["marks"] != len(MINUTES)).any():
        raise SystemExit(f"{(per_game['marks'] != len(MINUTES)).sum()} games do not have all {len(MINUTES)} moments.")
    got = per_game.groupby("y").size().to_dict()
    if got != expected:
        raise SystemExit("Games per season differ from core.games.")
    wrong = set(per_game.index[per_game["final"] != per_game["last"]])
    if wrong - gaps:
        raise SystemExit(f"The last running score differs from the final score in {len(wrong - gaps)} games not in core.known_gaps.")
    print(f"{len(per_game):,} games, {len(df):,} moments. Last running score equals the final score in all but "
          f"{len(wrong)} game(s), listed in core.known_gaps.")
    return df


def build(db_path: str) -> dict:
    df = read(db_path)
    df["lead"] = df["margin"].abs()
    tied = int((df["lead"] == 0).sum())
    obs = df[df["lead"] > 0].copy()
    obs["won"] = ((obs["margin"] > 0) == obs["home_won"]).astype(int)
    print(f"{len(obs):,} moments with a leader ({tied:,} tied moments left out); "
          f"{(obs['lead'] > MAX_LEAD).mean():.1%} of them are leads above {MAX_LEAD}, fitted but not drawn.")

    rng = np.random.default_rng(SEED)
    years = sorted(obs["y"].unique())
    out = {"seasons": [label(int(y) - 1) for y in years], "minutes": MINUTES, "max_lead": MAX_LEAD, "z90": Z90,
           "games": [], "spread": [], "se": [], "cells": [], "check": []}
    fitted_all, won_all, n_all = [], [], []
    for y in years:
        d = obs[obs["y"] == y]
        lead, mins, won = d["lead"].to_numpy(float), d["mins"].to_numpy(float), d["won"].to_numpy()
        game = pd.factorize(d["game_id"])[0]
        games = int(df.loc[df["y"] == y, "game_id"].nunique())
        # log-likelihood of every game at every spread on the grid
        ll = np.empty((game.max() + 1, len(GRID)))
        for j, s in enumerate(GRID):
            p = win_share(lead, mins, s)
            ll[:, j] = np.bincount(game, weights=np.where(won == 1, np.log(p), np.log(1 - p)), minlength=ll.shape[0])
        total = ll.sum(axis=0)
        k = int(total.argmax())
        if k in (0, len(GRID) - 1):
            raise SystemExit(f"{label(int(y) - 1)}: the spread is at the edge of the grid.")
        a, b, c = total[k - 1], total[k], total[k + 1]
        spread = float(GRID[k] + 0.01 * 0.5 * (a - c) / (a - 2 * b + c))
        draws = GRID[(rng.multinomial(ll.shape[0], np.full(ll.shape[0], 1 / ll.shape[0]), size=DRAWS) @ ll).argmax(axis=1)]
        se = float(draws.std(ddof=1))

        # counted: leads 1..MAX_LEAD by minutes left
        shown = d[d["lead"] <= MAX_LEAD]
        idx = (shown["lead"].to_numpy(int) - 1) * len(MINUTES) + (MINUTES[0] - shown["mins"].to_numpy(int))
        n = np.bincount(idx, minlength=MAX_LEAD * len(MINUTES))
        w = np.bincount(idx, weights=shown["won"], minlength=MAX_LEAD * len(MINUTES)).astype(int)
        # a plain check for the table: leaders at halftime within one point of the 90% lead
        safe = Z90 * spread * np.sqrt(24)
        near = d[(d["mins"] == 24) & (d["lead"].between(round(safe) - 1, round(safe) + 1))]
        out["games"].append(games)
        out["spread"].append(round(spread, 3))
        out["se"].append(round(se, 3))
        out["cells"].append({"n": n.tolist(), "w": w.tolist()})
        out["check"].append({"lead": int(round(safe)), "n": int(len(near)), "w": int(near["won"].sum())})
        fitted_all.append(win_share(lead, mins, spread)); won_all.append(won); n_all.append(len(d))
        print(f"{label(int(y) - 1)}: {games:,} games, spread {spread:.2f} (+/- {se:.2f}); 90% safe at halftime "
              f"{safe:.1f} (+/- {Z90 * se * np.sqrt(24):.1f}), after three quarters {Z90 * spread * np.sqrt(12):.1f}; "
              f"counted at halftime, leads {round(safe) - 1}-{round(safe) + 1}: {int(near['won'].sum())} of {len(near)} won")

    # ---- Does the curve match what was counted?
    fitted, won = np.concatenate(fitted_all), np.concatenate(won_all)
    out["calibration"] = []
    for lo, hi in zip(BANDS, BANDS[1:]):
        m = (fitted > lo) & (fitted <= hi) if lo > 0.5 else (fitted >= lo) & (fitted <= hi)
        row = {"from": lo, "to": hi, "n": int(m.sum()), "curve": round(float(fitted[m].mean()), 4), "counted": round(float(won[m].mean()), 4)}
        out["calibration"].append(row)
        if abs(row["curve"] - row["counted"]) > 0.01:
            raise SystemExit(f"Band {lo:.0%}-{hi:.0%}: the curve says {row['curve']:.1%}, counted {row['counted']:.1%}.")
    gap = max(abs(r["curve"] - r["counted"]) for r in out["calibration"])
    out["largest_gap"] = round(gap, 4)
    out["total_games"] = int(sum(out["games"]))
    print("Curve against counted, all seasons: " + ", ".join(f"{r['from']:.0%}-{r['to']:.0%}: {r['curve']:.1%} vs {r['counted']:.1%}"
                                                              for r in out["calibration"]) + f". Largest gap {gap:.2%}.")
    return out


if __name__ == "__main__":
    data = build(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DB)
    OUT.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {OUT.name}: {len(data['seasons'])} seasons, {OUT.stat().st_size / 1024:.0f} KB")
