"""Build the numbers behind sample 11 (the race: career totals, season by season).

Reads the NBA platform database (a local DuckDB file, opened read-only) and a
small reference file, and writes samples/data/stat_race.json, which the sample
page loads. The page never touches the database itself.

Run from the project folder:

    python -m samples.build_stat_race

The database starts at 1996-97, so on its own it cannot give a career total
for anyone who played earlier. The reference file, data/career_reference.csv,
fills that in. It holds public lists of career leaders (regular season, NBA
only) read on the date written in it: the first 50 for points, assists and
rebounds, the first 250 for three-pointers made. From it:

- a retired player who is in the database gets a starting figure for what he
  had before 1996-97: his career total on the list minus his database seasons;
- a player still active on the list started after 1996-97, so he starts at 0
  (the list also counts games after the database ends, so it is not used);
- a listed player who is not in the database retired before 1996-97 and stands
  at his career total throughout;
- a player in the database who is not on a list is exact if his first season
  on file is after 1996-97. If it is 1996-97 itself, what he had before is not
  known and he is left out; the build checks that this cannot matter.

Checks before writing, each of which stops the build:

- every listed, retired player whose first database season is 1998-99 or later
  must have a starting figure of exactly 0, or be named in MISSED_1996_97;
- no starting figure may be negative;
- in every season the twentieth-highest total must be at least the smallest
  total on the list, which guarantees that nobody left out belongs in the first
  twenty. Seasons named in KNOWN_SHORT are reported, not stopped on.

Three-pointers in 1996-97 are the one known short spot: places 17 to 20 there
are below the list's smallest total (865). The players most likely to belong
there were looked up one by one and added to the reference file (their source
says "player page"); Byron Scott (775) is twentieth as a result. Those rows do
not count towards the list's smallest total, so the season stays reported.
"""

import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

import duckdb
import pandas as pd

from samples.build_shot_mountain import DEFAULT_DB, label

DATA = Path(__file__).parent / "data"
OUT = DATA / "stat_race.json"
REFERENCE = DATA / "career_reference.csv"
STATS = ["pts", "ast", "reb", "fg3m"]
SHOW = 20          # bars on the page
KEEP = 24          # a few more, so that nobody is missing between two season ends
# The list's spelling -> the database's.
ALIASES = {"Marcus Morris": "Marcus Morris Sr.", "Reggie Bullock": "Reggie Bullock Jr.", "Steve Smith": "Steven Smith"}
# Played before 1996-97, sat out that season, and came back: a starting figure above 0 is right for them.
MISSED_1996_97 = {"Chuck Person"}
# Where the list is known not to be deep enough: the twentieth place there may be a few short of the truth.
KNOWN_SHORT = {("fg3m", 1997)}


def norm(name: str) -> str:
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower())


def build(db_path: str) -> dict:
    con = duckdb.connect(db_path, read_only=True)
    games = con.execute(f"""
        select player_id, season_end_year as y, count(*) filter (where min > 0) as games,
               {', '.join(f'sum({s})::bigint as {s}' for s in STATS)}
        from marts.player_game where season_type = 'regular' group by 1, 2""").df()
    theirs = con.execute(f"""
        select player_id, {', '.join(f'sum({s})::bigint as {s}' for s in STATS)}
        from marts.player_season where season_type = 'regular' group by 1""").df().set_index("player_id")
    names = dict(con.execute("select player_id, name from core.players").fetchall())
    con.close()

    reference = {s: [] for s in STATS}
    with open(REFERENCE, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            reference[row["stat"]].append({"name": row["name"], "total": int(row["career_total"]),
                                           "active": row["active"] == "1", "source": row["source"], "read_on": row["read_on"],
                                           "extra": "player page" in row["source"]})

    years = list(range(int(games["y"].min()), int(games["y"].max()) + 1))
    first = games.groupby("player_id")["y"].min()
    played = games.pivot(index="player_id", columns="y", values="games").reindex(columns=years).fillna(0) > 0
    out = {"first": years[0] - 1, "seasons": [label(y - 1) for y in years], "show": SHOW, "stats": {}, "sources": {}}
    for stat in STATS:
        running = games.pivot(index="player_id", columns="y", values=stat).reindex(columns=years).fillna(0).cumsum(axis=1)
        mismatch = [int(p) for p in running.index if int(running.loc[p, years[-1]]) != int(theirs.loc[p, stat])]
        if mismatch:
            raise SystemExit(f"{stat}: database totals differ from marts.player_season for players {mismatch[:5]}")
        final = running[years[-1]]

        # ---- Match the list to the database. Two database players can share a name: the list means the bigger one.
        by_name = {}
        for pid in sorted(running.index, key=lambda p: -final[p]):
            by_name.setdefault(norm(names[int(pid)]), pid)
        listed, before_file, exact = {}, [], 0
        for r in reference[stat]:
            pid = by_name.get(norm(ALIASES.get(r["name"], r["name"])))
            if pid is None:
                if r["active"]:
                    raise SystemExit(f"{stat}: {r['name']} is active on the list but not in the database.")
                before_file.append(r)
                continue
            start = 0 if r["active"] else r["total"] - int(final[pid])
            if start < 0:
                raise SystemExit(f"{stat}: {r['name']} has more in the database than on the list ({start}).")
            if not r["active"] and first[pid] > years[0]:
                if start == 0:
                    exact += 1
                elif r["name"] not in MISSED_1996_97:
                    raise SystemExit(f"{stat}: {r['name']} started after {years[0] - 1}-{str(years[0])[-2:]} but the list "
                                     f"has {start} more than the database.")
            listed[pid] = start
        main = [r for r in reference[stat] if not r["extra"]]
        cutoff = min(r["total"] for r in main)

        # ---- Everyone whose career total is known for every season.
        rows = []
        for pid in running.index:
            if pid in listed or first[pid] > years[0]:
                start = listed.get(pid, 0)
                rows.append({"id": int(pid), "name": names[int(pid)], "b": int(start),
                             "v": [int(v) + int(start) for v in running.loc[pid]],
                             "g": "".join("1" if on else "0" for on in played.loc[pid])})
        for n, r in enumerate(before_file):
            rows.append({"id": -(n + 1), "name": r["name"], "b": r["total"], "v": [r["total"]] * len(years),
                         "g": "0" * len(years)})
        table = pd.DataFrame({r["id"]: r["v"] for r in rows}, index=years).T
        rank = table.rank(axis=0, ascending=False, method="min")
        twentieth = table.apply(lambda c: c.nlargest(SHOW).iloc[-1])
        short = [y for y in years if twentieth[y] < cutoff]
        if any((stat, y) not in KNOWN_SHORT for y in short):
            raise SystemExit(f"{stat}: the list (smallest total {cutoff:,}) is not deep enough in {short}.")
        # The page draws the time between two season ends at an even pace: keep whoever is near the first twenty there too.
        keep = set(rank.index[(rank <= KEEP).any(axis=1)])
        for a, b in zip(years, years[1:]):
            for part in range(1, 10):
                keep |= set((table[a] + (table[b] - table[a]) * part / 10).nlargest(SHOW + 2).index)
        rows = sorted((r for r in rows if r["id"] in keep), key=lambda r: -r["v"][-1])
        out["stats"][stat] = rows
        src = main[0]
        out["sources"][stat] = {"name": src["source"], "read_on": src["read_on"], "listed": len(main),
                                "cutoff": cutoff, "short": [label(y - 1) for y in short]}
        started = sum(1 for r in rows if r["b"] > 0 and r["id"] > 0)
        print(f"{stat}: {len(main)} listed (smallest {cutoff:,}), {len(reference[stat]) - len(main)} looked up one by one; {exact} retired players who started after "
              f"{out['seasons'][0]} equal the database exactly; {len(before_file)} retired before {out['seasons'][0]}. "
              f"On the page: {len(rows)} players, {started} with a starting figure, "
              f"{sum(1 for r in rows if r['id'] < 0)} fixed at a final total."
              + (f" Not guaranteed complete in {[label(y - 1) for y in short]}." if short else " First twenty complete in every season."))
        print("   after " + out["seasons"][0] + ": " + ", ".join(f"{r['name']} {r['v'][0]:,}" for r in sorted(rows, key=lambda r: -r["v"][0])[:3])
              + " | after " + out["seasons"][-1] + ": " + ", ".join(f"{r['name']} {r['v'][-1]:,}" for r in rows[:3]))
    return out


if __name__ == "__main__":
    data = build(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DB)
    OUT.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {OUT.name}: {len(data['seasons'])} seasons, {OUT.stat().st_size / 1024:.0f} KB")
