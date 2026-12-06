"""Build the numbers behind sample 8 (the shot mountain).

Reads the NBA platform database (a local DuckDB file, opened read-only) and
writes one small file, samples/data/shot_mountain.json, which the sample page
loads. The page never touches the database itself.

Run from the project folder:

    python -m samples.build_shot_mountain
    python -m samples.build_shot_mountain "D:/somewhere/else/nba_platform.duckdb"

What goes in the file, for each regular season from 2010-11 (the first season
whose shot locations are precise enough to draw):

- the court cut into hexagons, with attempts, makes and points in each;
- the four zones' totals (rim, rest of the paint, mid-range, threes);
- one game's worth of real shots, drawn at random so that each zone and each
  result (made or missed) keeps its true share, for the arcs;
- the same three things for that season's playoffs, under "po", counted in the
  same hexagons.

Before writing, the zone totals are checked against the database's own
season summary (marts.shot_zones_league), for the regular seasons and for the
playoffs. A mismatch stops the build.
"""

import json
import math
import sys
from pathlib import Path

import duckdb
import numpy as np

DEFAULT_DB = "D:/nba_platform_data/nba_platform.duckdb"
OUT = Path(__file__).parent / "data" / "shot_mountain.json"

FIRST_END_YEAR = 2011          # 2010-11
HEX_RADIUS = 1.0               # feet, centre to corner
MAX_DEPTH_TENTHS = 347         # 34.75 ft past the hoop = 40 ft from the baseline
MIN_SHOTS_ALL_SEASONS = 200    # a hexagon with fewer regular-season shots than this is left off the court
UNUSUAL = {2011: "Shortened season", 2019: "COVID season", 2020: "COVID season"}  # by starting year

ZONES = ["rim", "paint", "mid", "three"]
ZONE_CASE = """case s.shot_zone_basic
    when 'Restricted Area' then 0
    when 'In The Paint (Non-RA)' then 1
    when 'Mid-Range' then 2
    else 3 end"""


def shots_of(kind: str) -> str:
    """The shots of the regular seasons ('regular') or of the playoffs ('playoffs'), as the tail of a query."""
    return f"""
    from core.shots s join core.games g using (game_id)
    where g.season_type = '{kind}' and g.season_end_year >= {FIRST_END_YEAR}
"""


def label(start_year: int) -> str:
    """2010 -> '2010-11'."""
    return f"{start_year}-{str(start_year + 1)[-2:]}"


def hex_of(x: np.ndarray, y: np.ndarray, radius: float = HEX_RADIUS) -> tuple[np.ndarray, np.ndarray]:
    """The hexagon (column q, row r) each point falls in. One hexagon is centred on the hoop."""
    q = (math.sqrt(3) / 3 * x - y / 3) / radius
    r = (2 / 3 * y) / radius
    s = -q - r
    rq, rr, rs = np.round(q), np.round(r), np.round(s)
    dq, dr, ds = np.abs(rq - q), np.abs(rr - r), np.abs(rs - s)
    fix_q = (dq > dr) & (dq > ds)
    fix_r = ~fix_q & (dr > ds)
    rq[fix_q] = (-rr - rs)[fix_q]
    rr[fix_r] = (-rq - rs)[fix_r]
    return rq.astype(int), rr.astype(int)


def hex_centre(q: int, r: int, radius: float = HEX_RADIUS) -> tuple[float, float]:
    return radius * math.sqrt(3) * (q + r / 2), radius * 1.5 * r


def shot_grid(con, kind: str = "regular"):
    """Every shot location of every season, counted. The court is drawn with the right corner on the
    viewer's right when facing the basket, so x is flipped here once."""
    return con.execute(f"""
        select g.season_end_year as y, -s.loc_x / 10.0 as x, s.loc_y / 10.0 as d,
               {ZONE_CASE} as zone, count(*) as fga, sum(s.made::int) as fgm,
               sum(case when s.made then (case when s.shot_type like '3PT%' then 3 else 2 end) else 0 end) as pts
        {shots_of(kind)} group by all""").df()


def quotas(counts: dict, n: int) -> dict:
    """Share n places among groups in proportion to their counts (largest remainders)."""
    total = sum(counts.values())
    exact = {k: v / total * n for k, v in counts.items()}
    out = {k: int(v) for k, v in exact.items()}
    for k in sorted(exact, key=lambda k: exact[k] - out[k], reverse=True)[: n - sum(out.values())]:
        out[k] += 1
    return out


def choose_hexes(grid) -> tuple[list, dict]:
    """The hexagons the court is cut into, from the regular seasons' shots: [x, y, zone] each, and (q, r) -> number."""
    on_court = grid[grid["d"] * 10 <= MAX_DEPTH_TENTHS].copy()
    on_court["q"], on_court["r"] = hex_of(on_court["x"].to_numpy(), on_court["d"].to_numpy())
    totals = on_court.groupby(["q", "r"])["fga"].sum()
    keep = []
    for (q, r), n in totals.items():
        cx, cy = hex_centre(q, r)
        if n >= MIN_SHOTS_ALL_SEASONS and abs(cx) <= 25.5 and -5.5 <= cy <= 35:
            keep.append((q, r))
    index = {qr: i for i, qr in enumerate(keep)}
    on_court["hex"] = [index.get(qr, -1) for qr in zip(on_court["q"], on_court["r"])]
    drawn = on_court[on_court["hex"] >= 0]
    main_zone = drawn.groupby(["hex", "zone"])["fga"].sum().unstack(fill_value=0).idxmax(axis=1)
    hexes = [[round(hex_centre(q, r)[0], 3), round(hex_centre(q, r)[1], 3), int(main_zone[i])]
             for i, (q, r) in enumerate(keep)]
    return hexes, index


def count(con, kind: str, grid, index: dict, n_hex: int) -> dict:
    """One kind of season ('regular' or 'playoffs'), year by year: games, zone totals, hexagon counts and arcs."""
    games = dict(con.execute(f"""
        select season_end_year, count(*) from core.games
        where season_type = '{kind}' and season_end_year >= {FIRST_END_YEAR}
        group by 1""").fetchall())

    # ---- Zone totals, checked against the database's own summary.
    zone_rows = grid.groupby(["y", "zone"])[["fga", "fgm", "pts"]].sum()
    ours = con.execute(f"""
        select g.season_end_year, s.shot_zone_basic, count(*), sum(s.made::int)
        {shots_of(kind)} group by 1, 2""").fetchall()
    theirs = {(y, z): (a, m) for y, z, a, m in con.execute(f"""
        select season_end_year, zone, fga, fgm from marts.shot_zones_league
        where season_type = '{kind}' and season_end_year >= {FIRST_END_YEAR}""").fetchall()}
    wrong = [(y, z, a, m, theirs.get((y, z))) for y, z, a, m in ours if theirs.get((y, z)) != (a, m)]
    if wrong or len(ours) != len(theirs):
        raise SystemExit(f"Zone totals ({kind}) differ from marts.shot_zones_league: {wrong[:5]}")
    print(f"Zone check ({kind}): {len(ours)} season-zone totals match marts.shot_zones_league exactly.")

    # ---- Hexagons.
    on_court = grid[grid["d"] * 10 <= MAX_DEPTH_TENTHS].copy()
    on_court["q"], on_court["r"] = hex_of(on_court["x"].to_numpy(), on_court["d"].to_numpy())
    on_court["hex"] = [index.get(qr, -1) for qr in zip(on_court["q"], on_court["r"])]
    drawn = on_court[on_court["hex"] >= 0]
    per = drawn.groupby(["y", "hex"])[["fga", "fgm", "pts"]].sum()
    share_drawn = drawn["fga"].sum() / grid["fga"].sum()
    print(f"Hexagons ({kind}): {n_hex}, holding {share_drawn:.2%} of all {int(grid['fga'].sum()):,} shots.")

    # ---- One game's worth of real shots a season, each zone and result at its true share.
    pool = con.execute(f"""
        select y, x, d, zone, made from (
            select g.season_end_year as y, -s.loc_x / 10.0 as x, s.loc_y / 10.0 as d,
                   {ZONE_CASE} as zone, s.made,
                   row_number() over (partition by g.season_end_year, {ZONE_CASE}, s.made
                                      order by hash(s.game_id, s.source_event_num)) as rn
            {shots_of(kind)} and s.loc_y <= {MAX_DEPTH_TENTHS})
        where rn <= 150 order by y, zone, made, rn""").df()
    pool["q"], pool["r"] = hex_of(pool["x"].to_numpy(), pool["d"].to_numpy())
    pool["hex"] = [index.get(qr, -1) for qr in zip(pool["q"], pool["r"])]

    out = {}
    for y in sorted(games):
        g = games[y]
        z = zone_rows.loc[y]
        fga = int(z["fga"].sum())
        a = np.zeros(n_hex, dtype=int)
        m = np.zeros(n_hex, dtype=int)
        p = np.zeros(n_hex, dtype=int)
        for h, row in per.loc[y].iterrows():
            a[h], m[h], p[h] = int(row["fga"]), int(row["fgm"]), int(row["pts"])

        strata = {}
        for zi in range(4):
            strata[(zi, True)] = int(z.loc[zi, "fgm"])
            strata[(zi, False)] = int(z.loc[zi, "fga"] - z.loc[zi, "fgm"])
        want = quotas(strata, round(fga / g))
        mine = pool[pool["y"] == y]
        arcs = []
        for (zi, made), n in want.items():
            rows = mine[(mine["zone"] == zi) & (mine["made"] == made)].head(n)
            if len(rows) < n:
                raise SystemExit(f"Not enough sampled shots for {y} ({kind}), zone {zi}, made {made}")
            arcs += [[round(float(r.x), 1), round(float(r.d), 1), int(made), int(r.hex)] for r in rows.itertuples()]
        # A fixed shuffle, so the arcs do not launch zone by zone.
        order = np.random.default_rng(y).permutation(len(arcs))
        arcs = [arcs[i] for i in order]

        out[y] = {
            "games": int(g), "fga": fga,
            "zones": {ZONES[zi]: {"a": int(z.loc[zi, "fga"]), "m": int(z.loc[zi, "fgm"]), "p": int(z.loc[zi, "pts"])}
                      for zi in range(4)},
            "a": a.tolist(), "m": m.tolist(), "p": p.tolist(), "arcs": arcs,
        }
        print(f"{label(y - 1)} {kind}: {g} games, {fga:,} shots, {fga / g:.1f} a game, {len(arcs)} arcs")
    return out


def build(db_path: str) -> dict:
    con = duckdb.connect(db_path, read_only=True)
    grid = shot_grid(con, "regular")
    hexes, index = choose_hexes(grid)
    regular = count(con, "regular", grid, index, len(hexes))
    playoffs = count(con, "playoffs", shot_grid(con, "playoffs"), index, len(hexes))
    con.close()
    if sorted(regular) != sorted(playoffs):
        raise SystemExit("The playoffs do not cover the same seasons as the regular seasons.")
    seasons = [{"season": y - 1, "label": label(y - 1), "note": UNUSUAL.get(y - 1, ""), **regular[y], "po": playoffs[y]}
               for y in sorted(regular)]
    return {"r": HEX_RADIUS, "zones": ZONES, "hexes": hexes, "seasons": seasons}


if __name__ == "__main__":
    data = build(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DB)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {OUT} ({OUT.stat().st_size / 1024:.0f} KB)")
