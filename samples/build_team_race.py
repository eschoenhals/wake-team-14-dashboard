"""Build the team history table and the numbers behind sample 12 (the race for team titles).

Run from the project folder:

    python -m samples.build_team_race

It writes two files to samples/data/:

- team_season_history.csv: the table. One row for each franchise in each season
  it played, 1946-47 to 2025-26 (BAA and NBA, not ABA): the name it played
  under, whether it made the playoffs, reached the Finals and won the title,
  and where each of those facts came from.
- team_race.json: running totals from that table, which the sample page loads.

Where each season's playoffs come from, in this order:

1. the course database (Courtside Basketball, read through dashboard/db.py
   with the team's own connection settings): every playoff game, 1946-47 to
   2022-23, except ten seasons it does not have;
2. the NBA platform database (a local DuckDB file, opened read-only): 1999-2000,
   2001-02, 2005-06 and 2023-24 to 2025-26;
3. public lists, for the seven seasons neither database has (1957-58,
   1958-59, 1960-61, 1964-65, 1968-69, 1993-94, 1995-96):
   data/finals_reference.csv (the champion and runner-up of every season) and
   data/playoff_teams_reference.csv (the playoff teams of those seven seasons).

From the games, a season's playoff teams are the teams in its playoff games
(plus the two tiebreaker losers in TIEBREAKERS);
its Finals is the series whose last game came last, and the champion is the
team with four wins in it.

Checks, each of which stops the build:

- every season from games: the Finals winner has four wins, and the champion
  and runner-up equal data/finals_reference.csv;
- every franchise's totals equal Basketball-Reference's franchise totals
  (data/team_titles_reference.csv, ABA seasons removed): seasons played (not
  counting 2026-27, under way), titles, conference titles since 1970-71 (the
  two Finals teams) and playoff appearances.

Neither database is written to.
"""

import csv
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

import duckdb
import pandas as pd

from dashboard import db
from samples.build_shot_mountain import DEFAULT_DB, label

DATA = Path(__file__).parent / "data"
TABLE = DATA / "team_season_history.csv"
OUT = DATA / "team_race.json"
FIRST, LAST = 1947, 2026            # season end years
CONFERENCES_FROM = 1971              # first season of the East and West conferences
# One spelling -> another, so that the lists and the two databases meet (applied inside norm).
ALIASES = {"fortwaynepistons": "ftwaynezollnerpistons", "laclippers": "losangelesclippers"}
# Teams whose only playoff game was a division tiebreaker, which the course database records as a
# regular-season game: 1948-03-23 Chicago Stags 75, Washington Capitols 72, and 1956-03-15 Syracuse
# Nationals 82, New York Knicks 77. Basketball-Reference counts them as playoff teams, and so does the table.
TIEBREAKERS = {(1948, "Washington Capitols"), (1956, "New York Knicks")}
# Franchise-seasons with no games in either database and missing from the course database's franchise history
# (which leaves out the Spurs, Wizards and Charlotte), from Basketball-Reference's franchise index. The first
# Baltimore Bullets folded in November 1954 after 14 games, which the league struck from its records.
EXTRA_HISTORY = [(1610612764, 1962, "Chicago Packers"), (1610612764, 1967, "Baltimore Bullets"),
                 (1610610024, 1955, "Baltimore Bullets")]
COURSE = "course database (Courtside)"
PLATFORM = "NBA platform database"


def norm(name: str) -> str:
    n = re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower())
    return ALIASES.get(n, n)


def read_csv(name: str) -> list[dict]:
    with open(DATA / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def course_games(engine) -> pd.DataFrame:
    df = pd.read_sql("""
        select right(season_id::text, 4)::int + 1 as y, season_type, game_date,
               team_id_home as home, team_name_home as home_name, team_id_away as away, team_name_away as away_name,
               case when wl_home = 'W' then team_id_home else team_id_away end as winner
        from game where season_type in ('Regular Season', 'Playoffs')""", engine)
    df["kind"] = df["season_type"].map({"Regular Season": "regular", "Playoffs": "playoffs"})
    return df.drop(columns="season_type")


def platform_games(con) -> pd.DataFrame:
    df = con.execute("""
        select g.season_end_year as y, g.season_type as kind, g.game_date, g.home_team_id as home, g.away_team_id as away,
               case when g.home_score > g.away_score then g.home_team_id else g.away_team_id end as winner,
               coalesce(h.team_name, th.name) as home_name, coalesce(a.team_name, ta.name) as away_name
        from core.games g
        left join (select season_end_year, team_id, min(team_name) team_name from core.team_xref group by 1, 2) h
               on h.season_end_year = g.season_end_year and h.team_id = g.home_team_id
        left join (select season_end_year, team_id, min(team_name) team_name from core.team_xref group by 1, 2) a
               on a.season_end_year = g.season_end_year and a.team_id = g.away_team_id
        join core.teams th on th.team_id = g.home_team_id join core.teams ta on ta.team_id = g.away_team_id""").df()
    return df


def finals_from_games(g: pd.DataFrame) -> tuple[int, int]:
    """The champion and runner-up of one season's playoff games."""
    g = g.assign(a=g[["home", "away"]].min(axis=1), b=g[["home", "away"]].max(axis=1))
    last = g.groupby(["a", "b"])["game_date"].max().idxmax()
    fin = g[(g["a"] == last[0]) & (g["b"] == last[1])]
    wins = fin["winner"].value_counts()
    if wins.iloc[0] != 4:
        raise SystemExit(f"{label(int(g['y'].iloc[0]) - 1)}: the Finals winner has {wins.iloc[0]} wins, not 4.")
    champ = int(wins.index[0])
    return champ, int(last[0] if last[1] == champ else last[1])


def build(db_path: str) -> tuple[list[dict], dict]:
    engine = db.engine_from_secrets()
    course = course_games(engine)
    history = pd.read_sql("select team_id, city, nickname, year_founded, year_active_till from team_history", engine)
    con = duckdb.connect(db_path, read_only=True)
    platform = platform_games(con)
    today = dict(con.execute("select team_id, name from core.teams").fetchall())
    con.close()

    # ---- Who played in each season, and under what name. The course database first, the platform for what it lacks.
    names = {}
    for src in (platform, course):                      # the course database's names win where both have the season
        for side in ("home", "away"):
            for (y, t), n in src.groupby(["y", side])[side + "_name"].agg(lambda s: s.mode().iloc[0]).items():
                names[(int(y), int(t))] = n
    # Seasons with no games on file (the course database lacks 1960-61, 1961-62, 1966-67, 1970-71, 1975-76 and
    # 1976-77): the course database's franchise history gives who played and under what name. Its last year,
    # 2019, means "still playing".
    regular = set(course.loc[course["kind"] == "regular", "y"]) | set(platform.loc[platform["kind"] == "regular", "y"])
    gaps = [y for y in range(FIRST, LAST + 1) if y not in regular]
    filled = 0
    for h in history.itertuples():
        till = LAST if h.year_active_till >= 2019 else h.year_active_till + 1
        for y in range(h.year_founded + 1, till + 1):
            if (y, int(h.team_id)) not in names and y in gaps:
                names[(y, int(h.team_id))] = f"{h.city} {h.nickname}"
                filled += 1
    for t, y, n in EXTRA_HISTORY:
        if (y, t) in names:
            raise SystemExit(f"EXTRA_HISTORY is no longer needed for {n} {label(y - 1)}.")
        names[(y, t)] = n
        filled += 1
    print(f"Seasons with no regular-season games on file: {[label(y - 1) for y in gaps]}; "
          f"{filled} franchise-seasons in them named from the franchise history")
    by_team = defaultdict(dict)
    for (y, t), n in names.items():
        by_team[t][y] = n
    lookup = {(y, norm(n)): t for (y, t), n in names.items()}

    def team_of(y: int, name: str) -> int:
        t = lookup.get((y, norm(name)))
        if t is None:
            raise SystemExit(f"{label(y - 1)}: '{name}' from a public list matches no team that played that season.")
        return t

    finals_ref = {int(r["season_end_year"]): (team_of(int(r["season_end_year"]), r["champion_as_named"]),
                                              team_of(int(r["season_end_year"]), r["runner_up_as_named"]))
                  for r in read_csv("finals_reference.csv")}
    teams_ref = defaultdict(set)
    for r in read_csv("playoff_teams_reference.csv"):
        teams_ref[int(r["season_end_year"])].add(team_of(int(r["season_end_year"]), r["team_as_named"]))

    # ---- Each season's playoffs, from the first source that has them.
    season = {}
    for y in range(FIRST, LAST + 1):
        for src, tag in ((course, COURSE), (platform, PLATFORM)):
            po = src[(src["y"] == y) & (src["kind"] == "playoffs")]
            if len(po):
                champ, runner = finals_from_games(po)
                if (champ, runner) != finals_ref[y]:
                    raise SystemExit(f"{label(y - 1)}: the {tag} gives {today.get(champ, champ)} over "
                                     f"{today.get(runner, runner)}; the public list does not.")
                season[y] = {"teams": set(po["home"]) | set(po["away"]), "champ": champ, "runner": runner,
                             "src_playoffs": tag, "src_finals": tag}
                break
        else:
            if y not in teams_ref:
                raise SystemExit(f"{label(y - 1)}: no source for the playoffs.")
            champ, runner = finals_ref[y]
            if not {champ, runner} <= teams_ref[y]:
                raise SystemExit(f"{label(y - 1)}: the Finals teams are not among the playoff teams.")
            season[y] = {"teams": teams_ref[y], "champ": champ, "runner": runner,
                         "src_playoffs": "Wikipedia: playoff bracket", "src_finals": "Wikipedia: List of NBA champions"}
        season[y]["tiebreak"] = {team_of(yy, n) for yy, n in TIEBREAKERS if yy == y}
        missing = season[y]["teams"] - {t for (yy, t) in names if yy == y}
        if missing:
            raise SystemExit(f"{label(y - 1)}: playoff teams {missing} have no season on file.")

    # ---- The table: one row a franchise a season.
    last_name = {t: by_team[t][max(by_team[t])] for t in by_team}
    rows = []
    for (y, t), n in sorted(names.items()):
        if not FIRST <= y <= LAST:
            continue
        s = season[y]
        rows.append({"season_end_year": y, "season": label(y - 1), "team_id": t,
                     "franchise_today": today.get(t, last_name[t] + " (defunct)"), "team_name": n,
                     "playoffs": int(t in s["teams"] or t in s["tiebreak"]), "finals": int(t in (s["champ"], s["runner"])),
                     "champion": int(t == s["champ"]),
                     "source_playoffs": ("lost a division tiebreaker (counted as Basketball-Reference does)"
                                         if t in s["tiebreak"] else s["src_playoffs"]),
                     "source_finals": s["src_finals"]})
    table = pd.DataFrame(rows)

    # ---- Reconcile every franchise with Basketball-Reference.
    ref = defaultdict(dict)
    for r in read_csv("team_titles_reference.csv"):
        ref[(norm(r["franchise"]), r["kind"])][r["stat"]] = int(r["nba_total"])
    ours = {"seasons": table.groupby("team_id")["season_end_year"].size(),
            "champ": table.groupby("team_id")["champion"].sum(),
            "conf": table[table["season_end_year"] >= CONFERENCES_FROM].groupby("team_id")["finals"].sum(),
            "playoffs": table.groupby("team_id")["playoffs"].sum()}
    bad, checked = [], 0
    for t in table["team_id"].unique():
        key = (norm(today[t]), "active") if t in today else (norm(last_name[t]), "defunct")
        if key not in ref:
            raise SystemExit(f"No Basketball-Reference totals for {key[0]} ({key[1]}).")
        for stat, s in ours.items():
            checked += 1
            mine = int(s.get(t, 0))
            theirs = ref[key][stat] - (1 if stat == "seasons" and key[1] == "active" else 0)   # 2026-27 is under way
            if mine != theirs:
                bad.append(f"{today.get(t, last_name[t])} {stat}: {mine} here, {theirs} on Basketball-Reference")
    if bad:
        raise SystemExit("Totals differ:\n  " + "\n  ".join(bad))
    if len(ref) != table["team_id"].nunique():
        raise SystemExit(f"Basketball-Reference lists {len(ref)} franchises; the table has {table['team_id'].nunique()}.")

    # ---- Running totals for the page.
    years = list(range(FIRST, LAST + 1))
    short = {COURSE: "course database", PLATFORM: "NBA platform database", "Wikipedia: playoff bracket": "public lists"}
    out = {"seasons": [label(y - 1) for y in years], "source": [short[season[y]["src_playoffs"]] for y in years],
           "stats": {}}
    for stat, col, start in (("champ", "champion", FIRST), ("conf", "finals", FIRST), ("playoffs", "playoffs", FIRST)):
        teams = []
        for t, g in table.groupby("team_id"):
            g = g.set_index("season_end_year")
            played = [y in g.index for y in years]
            added = [int(g[col].get(y, 0)) for y in years]
            first = played.index(True)
            v, run = [], 0
            for i, y in enumerate(years):
                run += added[i]
                v.append(None if i < first else run)
            # Names: [season index, name] each time the name changes.
            nm, prev = [], None
            for i, y in enumerate(years):
                if y in g.index and g.at[y, "team_name"] != prev:
                    prev = g.at[y, "team_name"]
                    nm.append([i, prev])
            teams.append({"id": int(t), "today": today.get(int(t), ""), "names": nm, "v": v,
                          "a": "".join(str(x) for x in added), "p": "".join("1" if x else "0" for x in played)})
        out["stats"][stat] = sorted(teams, key=lambda r: (-r["v"][-1], r["id"]))
    print(f"Table: {len(table):,} franchise-seasons, {table['team_id'].nunique()} franchises, {len(years)} seasons. "
          f"Sources of the playoffs: " + ", ".join(f"{k} {v}" for k, v in table.drop_duplicates("season_end_year")
                                                    ["source_playoffs"].value_counts().items()) + " seasons.")
    print(f"Reconciled with Basketball-Reference: {checked} franchise totals, all equal.")
    for stat in out["stats"]:
        top = out["stats"][stat][:5]
        print(f"  {stat}: " + ", ".join(f"{r['today'] or r['names'][-1][1]} {r['v'][-1]}" for r in top))
    return rows, out


if __name__ == "__main__":
    rows, data = build(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DB)
    with open(TABLE, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    OUT.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {TABLE.name} ({TABLE.stat().st_size / 1024:.0f} KB) and {OUT.name} ({OUT.stat().st_size / 1024:.0f} KB)")
