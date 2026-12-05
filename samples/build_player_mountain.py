"""Build the numbers behind sample 9 (one player's shot mountain).

Reads the NBA platform database (a local DuckDB file, opened read-only) and
writes four small files into samples/data/, which the samples app reads.
The app never touches the database itself.

Run from the project folder, after samples.build_shot_mountain (this build
takes the league's seasons and arcs from data/shot_mountain.json):

    python -m samples.build_player_mountain

One player's season is far fewer shots than the league's, so this sample cuts
the court into larger hexagons than sample 8 does: 1.5 feet from centre to
corner, not 1.0, which is two and a quarter times the area. With the smaller
ones, six spots in ten were empty in a typical player-season.

A player-season is included when the player took at least 300 shots in that
regular season, from 2010-11 on. For each one the tables hold:

- player_seasons.parquet: name, games, shots, and the four zones' totals;
- player_hex.parquet: attempts, makes and points in each hexagon;
- player_arcs.parquet: 150 of the player's real shots, drawn at random so
  that each zone and each result (made or missed) keeps its true share;
- player_grid.json: the larger hexagons, and the league's seasons counted in
  them, for the League and Difference views.

Before writing, every player's zone totals are checked against the
database's own summary (marts.shot_zones_player). A mismatch stops the build.
"""

import json
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from samples.build_shot_mountain import (DEFAULT_DB, FIRST_END_YEAR, MAX_DEPTH_TENTHS, ZONE_CASE,
                                         hex_centre, hex_of, quotas, shot_grid)

DATA = Path(__file__).parent / "data"
GRID = DATA / "player_grid.json"
HEX_RADIUS = 1.5               # feet, centre to corner (sample 8 uses 1.0)
MIN_SHOTS_ALL_SEASONS = 450    # league shots a hexagon needs, over all seasons, to be on the court
MIN_SHOTS = 300
ARCS = 150
ZONE_NAMES = {"Restricted Area": 0, "In The Paint (Non-RA)": 1, "Mid-Range": 2}   # everything else is a three


def league_on_grid(con, league: dict) -> tuple[dict, dict]:
    """The league's seasons counted in the larger hexagons: the file's content, and (q, r) -> hexagon number."""
    grid = shot_grid(con)
    on_court = grid[grid["d"] * 10 <= MAX_DEPTH_TENTHS].copy()
    on_court["q"], on_court["r"] = hex_of(on_court["x"].to_numpy(), on_court["d"].to_numpy(), HEX_RADIUS)
    keep = []
    for (q, r), n in on_court.groupby(["q", "r"])["fga"].sum().items():
        cx, cy = hex_centre(q, r, HEX_RADIUS)
        if n >= MIN_SHOTS_ALL_SEASONS and abs(cx) <= 25.5 and -5.5 <= cy <= 35:
            keep.append((int(q), int(r)))
    index = {qr: i for i, qr in enumerate(keep)}
    on_court["hex"] = [index.get(qr, -1) for qr in zip(on_court["q"], on_court["r"])]
    drawn = on_court[on_court["hex"] >= 0]
    main_zone = drawn.groupby(["hex", "zone"])["fga"].sum().unstack(fill_value=0).idxmax(axis=1)
    hexes = [[round(hex_centre(q, r, HEX_RADIUS)[0], 3), round(hex_centre(q, r, HEX_RADIUS)[1], 3), int(main_zone[i])]
             for i, (q, r) in enumerate(keep)]
    per = drawn.groupby(["y", "hex"])[["fga", "fgm", "pts"]].sum()
    all_shots = grid.groupby("y")["fga"].sum()

    seasons = []
    for s in league["seasons"]:
        y = s["season"] + 1
        if int(all_shots[y]) != s["fga"]:
            raise SystemExit(f"{s['label']}: {int(all_shots[y]):,} shots here, {s['fga']:,} in shot_mountain.json. "
                             "Run samples.build_shot_mountain again first.")
        a = np.zeros(len(hexes), dtype=int)
        m = np.zeros(len(hexes), dtype=int)
        p = np.zeros(len(hexes), dtype=int)
        for h, row in per.loc[y].iterrows():
            a[h], m[h], p[h] = int(row["fga"]), int(row["fgm"]), int(row["pts"])
        # The league's arcs are the ones sample 8 flies; only the hexagon each starts from is new.
        spots = np.array([[arc[0], arc[1]] for arc in s["arcs"]])
        q, r = hex_of(spots[:, 0], spots[:, 1], HEX_RADIUS)
        arcs = [[arc[0], arc[1], arc[2], index.get((int(qq), int(rr)), -1)] for arc, qq, rr in zip(s["arcs"], q, r)]
        seasons.append({"season": s["season"], "label": s["label"], "games": s["games"], "fga": s["fga"],
                        "zones": s["zones"], "a": a.tolist(), "m": m.tolist(), "p": p.tolist(), "arcs": arcs})
    print(f"Hexagons: {len(hexes)} of {HEX_RADIUS} ft, holding {drawn['fga'].sum() / grid['fga'].sum():.2%} "
          f"of the league's {int(grid['fga'].sum()):,} shots.")
    return {"r": HEX_RADIUS, "zones": league["zones"], "hexes": hexes, "seasons": seasons}, index


def build(db_path: str) -> tuple[dict[str, pd.DataFrame], dict]:
    con = duckdb.connect(db_path, read_only=True)
    league = json.loads((DATA / "shot_mountain.json").read_text(encoding="utf-8"))
    grid, index = league_on_grid(con, league)

    # Every shot of every qualifying player-season. `pick` puts them in a fixed random order.
    shots = con.execute(f"""
        with q as (
            select s.player_id, g.season_end_year as y
            from core.shots s join core.games g using (game_id)
            where g.season_type = 'regular' and g.season_end_year >= {FIRST_END_YEAR}
            group by 1, 2 having count(*) >= {MIN_SHOTS}
        )
        select s.player_id, g.season_end_year as y, -s.loc_x / 10.0 as x, s.loc_y / 10.0 as d,
               {ZONE_CASE} as zone, s.made,
               case when s.made then (case when s.shot_type like '3PT%' then 3 else 2 end) else 0 end as pts,
               hash(s.game_id, s.source_event_num) as pick
        from core.shots s join core.games g using (game_id) join q on q.player_id = s.player_id and q.y = g.season_end_year
        where g.season_type = 'regular'""").df()
    print(f"{len(shots):,} shots by {shots['player_id'].nunique()} players "
          f"in {len(shots.groupby(['player_id', 'y']))} player-seasons.")

    # ---- Zone totals, checked against the database's own summary.
    zones = shots.groupby(["player_id", "y", "zone"]).agg(a=("made", "size"), m=("made", "sum"), p=("pts", "sum"))
    theirs = con.execute(f"""
        select player_id, season_end_year as y, zone, fga, fgm from marts.shot_zones_player
        where season_type = 'regular' and season_end_year >= {FIRST_END_YEAR}""").df()
    theirs["zone"] = theirs["zone"].map(ZONE_NAMES).fillna(3).astype(int)
    theirs = theirs.groupby(["player_id", "y", "zone"])[["fga", "fgm"]].sum()
    both = zones.join(theirs, how="left")
    wrong = both[(both["a"] != both["fga"]) | (both["m"] != both["fgm"])]
    if len(wrong):
        raise SystemExit(f"Zone totals differ from marts.shot_zones_player:\n{wrong.head()}")
    print(f"Zone check: {len(both):,} player-season-zone totals match marts.shot_zones_player exactly.")

    # ---- Games played and names.
    games = con.execute(f"""
        select player_id, season_end_year as y, count(distinct game_id) as games
        from marts.player_game where season_type = 'regular' and min > 0
          and season_end_year >= {FIRST_END_YEAR} group by 1, 2""").df()
    names = con.execute("select player_id, name from core.players").df()
    box = con.execute(f"""
        select player_id, season_end_year as y, sum(fga) as box_fga from marts.player_season
        where season_type = 'regular' and season_end_year >= {FIRST_END_YEAR} group by 1, 2""").df()
    con.close()

    wide = zones.unstack("zone", fill_value=0)
    wide.columns = [f"z{z}{k}" for k, z in wide.columns]
    seasons = wide.reset_index()
    seasons["fga"] = seasons[[f"z{z}a" for z in range(4)]].sum(axis=1)
    seasons = seasons.merge(games, on=["player_id", "y"], how="left").merge(names, on="player_id", how="left")
    if seasons["games"].isna().any() or seasons["name"].isna().any():
        raise SystemExit("A player-season has no games or no name.")
    check = seasons.merge(box, on=["player_id", "y"], how="left")
    same = (check["fga"] == check["box_fga"]).mean()
    worst = (check["fga"] - check["box_fga"]).abs().max()
    print(f"Box-score check: shots equal the box score's attempts in {same:.1%} of player-seasons "
          f"(largest gap {worst:.0f} shots).")
    seasons["season"] = seasons["y"] - 1
    seasons["games"] = seasons["games"].astype(int)

    # ---- Hexagons: the larger ones, shared with the league's seasons in player_grid.json.
    q, r = hex_of(shots["x"].to_numpy(), shots["d"].to_numpy(), HEX_RADIUS)
    on_court = (shots["d"] * 10 <= MAX_DEPTH_TENTHS).to_numpy()
    shots["hex"] = [index.get((int(qq), int(rr)), -1) if ok else -1 for qq, rr, ok in zip(q, r, on_court)]
    drawn = shots[shots["hex"] >= 0]
    hexes = (drawn.groupby(["player_id", "y", "hex"]).agg(a=("made", "size"), m=("made", "sum"), p=("pts", "sum"))
             .reset_index())
    print(f"Hexagons hold {len(drawn) / len(shots):.2%} of these shots.")
    used = hexes.groupby(["player_id", "y"]).agg(cells=("hex", "size"), one=("a", lambda v: int((v == 1).sum())))
    print(f"A typical player-season uses {used['cells'].median():.0f} of the {len(grid['hexes'])} hexagons "
          f"({1 - used['cells'].median() / len(grid['hexes']):.0%} empty); "
          f"{used['one'].sum() / used['cells'].sum():.0%} of used hexagons hold a single shot.")

    # ---- The arcs: 150 real shots a player-season, each zone and result at its true share.
    pool = shots[on_court].sort_values(["player_id", "y", "zone", "made", "pick"])
    pool["rank"] = pool.groupby(["player_id", "y", "zone", "made"]).cumcount()
    counts = shots.groupby(["player_id", "y", "zone", "made"]).size()
    want = {}
    for (pid, y), group in counts.groupby(level=[0, 1]):
        strata = {(z, bool(made)): int(n) for (_, _, z, made), n in group.items()}
        for key, n in quotas(strata, ARCS).items():
            want[(pid, y) + key] = n
    quota = pd.Series(want, name="quota").rename_axis(["player_id", "y", "zone", "made"]).reset_index()
    arcs = pool.merge(quota, on=["player_id", "y", "zone", "made"])
    arcs = arcs[arcs["rank"] < arcs["quota"]]
    short = ARCS - arcs.groupby(["player_id", "y"]).size()
    print(f"Arcs: {len(arcs):,} in all; {int((short > 0).sum())} player-seasons are short "
          f"(by at most {int(short.max())}), where a sampled shot was from beyond 40 feet.")

    def season_of(df):
        out = df.copy()
        out["season"] = out["y"] - 1
        return out.drop(columns="y")

    return {
        "player_seasons": seasons[["player_id", "name", "season", "games", "fga"]
                                  + [f"z{z}{k}" for z in range(4) for k in "amp"]],
        "player_hex": season_of(hexes).astype({"hex": "int16", "a": "int16", "m": "int16", "p": "int16"}),
        # In their fixed random order, so the arcs do not launch zone by zone. Spots in tenths of a foot.
        "player_arcs": season_of(arcs.sort_values(["player_id", "y", "pick"])
                                 .assign(x10=lambda t: (t["x"] * 10).round().astype("int16"),
                                         d10=lambda t: (t["d"] * 10).round().astype("int16"))
                                 [["player_id", "y", "x10", "d10", "made", "hex"]]).astype({"hex": "int16"}),
    }, grid


if __name__ == "__main__":
    tables, grid = build(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DB)
    GRID.write_text(json.dumps(grid, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {GRID.name}: {len(grid['hexes'])} hexagons, {GRID.stat().st_size / 1024:.0f} KB")
    for name, table in tables.items():
        path = DATA / f"{name}.parquet"
        table.to_parquet(path, index=False, compression="zstd")
        print(f"Wrote {path.name}: {len(table):,} rows, {path.stat().st_size / 1024:.0f} KB")
