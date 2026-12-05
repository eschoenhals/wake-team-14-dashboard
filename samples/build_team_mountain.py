"""Build the numbers behind sample 10 (one team's shot mountain, at both ends of the floor).

Reads the NBA platform database (a local DuckDB file, opened read-only) and
writes three small tables into samples/data/, which the samples app reads.
The app never touches the database itself.

Run from the project folder, after samples.build_shot_mountain (this build
uses the same hexagons, read from data/shot_mountain.json):

    python -m samples.build_team_mountain

Every team's every regular season from 2010-11 is included, twice: once for
the shots the team took (offense) and once for the shots its opponents took
against it (defense). A shot's defending team is the other team in the game.
For each team, season and side the tables hold:

- team_seasons.parquet: the team's name that season, games, shots, and the
  four zones' totals;
- team_hex.parquet: attempts, makes and points in each hexagon;
- team_arcs.parquet: 150 real shots, drawn at random so that each zone and
  each result (made or missed) keeps its true share.

Before writing, every zone total is checked against the database's own summary
(marts.shot_zones_team), and each season's shots are checked to add up to the
league's. A mismatch stops the build.
"""

import json
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from samples.build_shot_mountain import DEFAULT_DB, FIRST_END_YEAR, MAX_DEPTH_TENTHS, ZONE_CASE, hex_of, quotas

DATA = Path(__file__).parent / "data"
ARCS = 150
SIDES = ["offense", "defense"]     # stored as 0 and 1
ZONE_NAMES = {"Restricted Area": 0, "In The Paint (Non-RA)": 1, "Mid-Range": 2}   # everything else is a three
KEY = ["team_id", "y", "side"]


def build(db_path: str) -> dict[str, pd.DataFrame]:
    con = duckdb.connect(db_path, read_only=True)
    league = json.loads((DATA / "shot_mountain.json").read_text(encoding="utf-8"))

    # Every shot once, with the team that took it and the team it was taken against.
    shots = con.execute(f"""
        select s.team_id as team_0,
               case when s.team_id = g.home_team_id then g.away_team_id else g.home_team_id end as team_1,
               g.season_end_year as y, -s.loc_x / 10.0 as x, s.loc_y / 10.0 as d,
               {ZONE_CASE} as zone, s.made,
               case when s.made then (case when s.shot_type like '3PT%' then 3 else 2 end) else 0 end as pts,
               hash(s.game_id, s.source_event_num) as pick
        from core.shots s join core.games g using (game_id)
        where g.season_type = 'regular' and g.season_end_year >= {FIRST_END_YEAR}""").df()
    print(f"{len(shots):,} shots by {shots['team_0'].nunique()} teams in {shots['y'].nunique()} seasons.")

    # ---- Hexagons: the same ones the league sample uses.
    cx = np.array([h[0] for h in league["hexes"]])
    cy = np.array([h[1] for h in league["hexes"]])
    index = {(int(q), int(r)): i for i, (q, r) in enumerate(zip(*hex_of(cx, cy)))}
    q, r = hex_of(shots["x"].to_numpy(), shots["d"].to_numpy())
    shots["on_court"] = (shots["d"] * 10 <= MAX_DEPTH_TENTHS).to_numpy()
    shots["hex"] = [index.get((int(qq), int(rr)), -1) if ok else -1 for qq, rr, ok in zip(q, r, shots["on_court"])]

    # ---- Each shot counts for two teams: the one that took it (side 0) and the one that defended it (side 1).
    both = pd.concat([shots.rename(columns={f"team_{side}": "team_id"}).drop(columns=f"team_{1 - side}")
                      .assign(side=side) for side in (0, 1)], ignore_index=True)

    # ---- Zone totals, checked against the database's own summary.
    zones = both.groupby(KEY + ["zone"]).agg(a=("made", "size"), m=("made", "sum"), p=("pts", "sum"))
    theirs = con.execute(f"""
        select team_id, season_end_year as y, side, zone, fga, fgm from marts.shot_zones_team
        where season_type = 'regular' and season_end_year >= {FIRST_END_YEAR}""").df()
    theirs["zone"] = theirs["zone"].map(ZONE_NAMES).fillna(3).astype(int)
    theirs["side"] = theirs["side"].map({name: n for n, name in enumerate(SIDES)})
    theirs = theirs.groupby(KEY + ["zone"])[["fga", "fgm"]].sum()
    joined = zones.join(theirs, how="outer")
    wrong = joined[(joined["a"] != joined["fga"]) | (joined["m"] != joined["fgm"])]
    if len(wrong):
        raise SystemExit(f"Zone totals differ from marts.shot_zones_team:\n{wrong.head()}")
    print(f"Zone check: {len(joined):,} team-season-side-zone totals match marts.shot_zones_team exactly.")

    wide = zones.unstack("zone", fill_value=0)
    wide.columns = [f"z{z}{k}" for k, z in wide.columns]
    seasons = wide.reset_index()
    seasons["fga"] = seasons[[f"z{z}a" for z in range(4)]].sum(axis=1)

    # ---- Each season's shots, added over the teams, are the league's, at both ends.
    ours = seasons.groupby(["y", "side"])["fga"].sum()
    for s in league["seasons"]:
        for side in (0, 1):
            if int(ours[(s["season"] + 1, side)]) != s["fga"]:
                raise SystemExit(f"{s['label']}, {SIDES[side]}: the teams' shots do not add up to the league's.")
    print(f"League check: in all {len(league['seasons'])} seasons the teams' shots add up to the league's, at both ends.")

    # ---- Games, the box score's attempts, and the name each team carried that season.
    box = con.execute(f"""
        select team_id, season_end_year as y, games, fga as box_fga from marts.team_season
        where season_type = 'regular' and season_end_year >= {FIRST_END_YEAR}""").df()
    then = con.execute(f"""
        select team_id, season_end_year as y, mode(team_name) as name from core.team_xref
        where season_end_year >= {FIRST_END_YEAR} group by 1, 2""").df()
    now = con.execute("select team_id, name as team from core.teams").df()
    con.close()
    seasons = seasons.merge(box, on=["team_id", "y"], how="left").merge(then, on=["team_id", "y"], how="left") \
                     .merge(now, on="team_id", how="left")
    seasons["name"] = seasons["name"].fillna(seasons["team"])
    if seasons[["games", "name", "team"]].isna().any().any():
        raise SystemExit("A team-season has no games or no name.")
    own = seasons[seasons["side"] == 0]
    print(f"Box-score check: shots equal the box score's attempts in {(own['fga'] == own['box_fga']).mean():.1%} "
          f"of team-seasons (largest gap {(own['fga'] - own['box_fga']).abs().max():.0f} shots).")
    renamed = seasons[seasons["name"] != seasons["team"]].groupby("team")["name"].unique()
    print("Earlier names:", "; ".join(f"{team}: {', '.join(names)}" for team, names in renamed.items()) or "none")
    seasons["season"] = seasons["y"] - 1
    seasons["games"] = seasons["games"].astype(int)

    drawn = both[both["hex"] >= 0]
    hexes = drawn.groupby(KEY + ["hex"]).agg(a=("made", "size"), m=("made", "sum"), p=("pts", "sum")).reset_index()
    used = hexes.groupby(KEY).agg(cells=("hex", "size"), one=("a", lambda v: int((v == 1).sum())))
    print(f"Hexagons hold {len(drawn) / len(both):.2%} of these shots. A typical team-season uses "
          f"{used['cells'].median():.0f} of the {len(league['hexes'])} hexagons "
          f"({1 - used['cells'].median() / len(league['hexes']):.0%} empty); "
          f"{used['one'].sum() / used['cells'].sum():.0%} of used hexagons hold a single shot.")

    # ---- The arcs: 150 real shots a team-season-side, each zone and result at its true share.
    pool = both[both["on_court"]].sort_values(KEY + ["zone", "made", "pick"])
    pool["rank"] = pool.groupby(KEY + ["zone", "made"]).cumcount()
    counts = both.groupby(KEY + ["zone", "made"]).size()
    want = {}
    for key, group in counts.groupby(level=[0, 1, 2]):
        strata = {(z, bool(made)): int(n) for (_, _, _, z, made), n in group.items()}
        for stratum, n in quotas(strata, ARCS).items():
            want[key + stratum] = n
    quota = pd.Series(want, name="quota").rename_axis(KEY + ["zone", "made"]).reset_index()
    arcs = pool.merge(quota, on=KEY + ["zone", "made"])
    arcs = arcs[arcs["rank"] < arcs["quota"]]
    short = ARCS - arcs.groupby(KEY).size()
    print(f"Arcs: {len(arcs):,} in all; {int((short > 0).sum())} team-season-sides are short "
          f"(by at most {int(short.max())}), where a sampled shot was from beyond 40 feet.")

    def season_of(df):
        out = df.copy()
        out["season"] = out["y"] - 1
        return out.drop(columns="y")

    return {
        "team_seasons": seasons[["team_id", "team", "name", "season", "side", "games", "fga"]
                                + [f"z{z}{k}" for z in range(4) for k in "amp"]],
        "team_hex": season_of(hexes).astype({"side": "int8", "hex": "int16", "a": "int16", "m": "int16", "p": "int16"}),
        # In their fixed random order, so the arcs do not launch zone by zone. Spots in tenths of a foot.
        "team_arcs": season_of(arcs.sort_values(KEY + ["pick"])
                               .assign(x10=lambda t: (t["x"] * 10).round().astype("int16"),
                                       d10=lambda t: (t["d"] * 10).round().astype("int16"))
                               [KEY + ["x10", "d10", "made", "hex"]]).astype({"side": "int8", "hex": "int16"}),
    }


if __name__ == "__main__":
    tables = build(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DB)
    for name, table in tables.items():
        path = DATA / f"{name}.parquet"
        table.to_parquet(path, index=False, compression="zstd")
        print(f"Wrote {path.name}: {len(table):,} rows, {path.stat().st_size / 1024:.0f} KB")
