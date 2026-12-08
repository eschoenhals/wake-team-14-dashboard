"""Build the numbers behind sample 14 (how many of their teams' games the top scorers play).

Reads the NBA platform database (a local DuckDB file, opened read-only) and
writes samples/data/star_games.json, which the sample page loads. The page
never touches the database itself.

Run from the project folder:

    python -m samples.build_star_games

Who counts. In each regular season from 1996-97 to 2025-26, the thirty players
with the most points a game, among those who played at least MIN_GAMES games.

What is counted. For each of them, every game his team played while he was on
it, in order, and whether he played in it (he has a line in that game's box
score, however short the appearance; the database's season table counts games
the same way). A player who
changed teams is followed from one to the next: he is on a team from his first
game for it until his first game for the next one. A game he did not play in
is a missed game, whatever the reason: the database does not record whether he
was hurt, rested or suspended. Missed games in a row form an absence; each
missed game is marked by the length of the absence it belongs to (1 or 2
games, 3 to 9, 10 or more).

Checks, each of which stops the build:

- every player's games played equal the database's season table
  (marts.player_season, added over his teams);
- for a player with one team all season, the games counted equal that team's
  games in marts.team_season;
- the games played and missed add up to the games counted.

The build also prints the season figures under two other minimums (10 and 41
games), to show that the finding does not hang on the choice.

Two things are added to test what the sheet suggests.

- The second night of a back-to-back: a game his team played the day after
  another of its games. If short absences are rest, they should fall on those
  nights more than on others. The count of such games is checked against a
  separate count made in the database.
- A comparison group: the next sixty scorers (ranks 31 to 90, same minimum of
  games), counted the same way, to see whether the fall is special to the top
  thirty. The next 120 (ranks 31 to 150) are printed and kept for the table.
"""

import json
import sys
from pathlib import Path

import duckdb
import pandas as pd

from samples.build_shot_mountain import DEFAULT_DB, label

OUT = Path(__file__).parent / "data" / "star_games.json"
STARS = 30
MIN_GAMES = 20
SHORT, LONG = 2, 10          # an absence of 1-2 games is short; of 10 or more, long
NEXT, WIDE = 60, 120         # the comparison groups: ranks 31 to 90, and 31 to 150
EARLY, LATE = 8, 5           # the first eight seasons and the last five, for the printout


def read(db_path: str):
    con = duckdb.connect(db_path, read_only=True)
    pg = con.execute("""select season_end_year as y, player_id, team_id, game_id, game_date, min, pts
                        from marts.player_game where season_type = 'regular'""").df()
    tg = con.execute("""select season_end_year as y, team_id, game_id, game_date
                        from marts.team_game where season_type = 'regular'""").df()
    theirs = con.execute("""select season_end_year as y, player_id, sum(games)::int as games
                            from marts.player_season where season_type = 'regular' group by 1, 2""").df()
    team_games = con.execute("""select season_end_year as y, team_id, games from marts.team_season
                                where season_type = 'regular'""").df()
    # second nights of back-to-backs, counted in the database, to check the count made here
    second_nights = dict(con.execute("""
        select y, count(*) from (
            select season_end_year as y,
                   date_diff('day', lag(game_date::date) over (partition by season_end_year, team_id order by game_date),
                             game_date::date) as gap
            from marts.team_game where season_type = 'regular') where gap = 1 group by 1""").fetchall())
    names = dict(con.execute("select player_id, name from core.players").fetchall())
    abbr = {(y, t): k for y, t, k in con.execute(
        "select season_end_year, team_id, min(source_team_key) from core.team_xref group by 1, 2").fetchall()}
    con.close()
    return pg, tg, theirs, team_games, names, abbr, second_nights


def sequence(mine: pd.DataFrame, team_schedule: dict, y: int) -> tuple[list[bool], list[int], list[bool]]:
    """Every game the player's teams played while he was on them, in order: did he play, for which team,
    and was it the second night of a back-to-back."""
    mine = mine.sort_values("game_date")
    played = set(mine["game_id"])
    starts = mine[mine["team_id"] != mine["team_id"].shift()][["team_id", "game_date"]].values.tolist()
    seq, teams, second = [], [], []
    for k, (team, first) in enumerate(starts):
        t = team_schedule[(y, team)]
        lo = first if k else pd.Timestamp.min
        hi = starts[k + 1][1] if k + 1 < len(starts) else pd.Timestamp.max
        window = t[(t["game_date"] >= lo) & (t["game_date"] < hi)]
        seq += [g in played for g in window["game_id"]]
        second += window["second"].tolist()
        if team not in teams:
            teams.append(team)
    return seq, teams, second


def mark(seq: list[bool]) -> str:
    """'1' played; 'a', 'b', 'c' missed, in an absence of 1-2, 3-9, 10 or more games."""
    out, n = [], 0
    for v in seq + [True]:
        if not v:
            n += 1
            continue
        if n:
            out += ["a" if n <= SHORT else "c" if n >= LONG else "b"] * n
            n = 0
        out.append("1")
    return "".join(out[:-1])


def build(db_path: str) -> dict:
    pg, tg, theirs, team_games, names, abbr, second_nights = read(db_path)
    schedule = {}
    for k, v in tg.groupby(["y", "team_id"]):
        v = v.sort_values("game_date").copy()
        v["second"] = v["game_date"].dt.normalize().diff().dt.days == 1      # the team also played the day before
        schedule[k] = v
    mine = pd.concat(schedule.values()).groupby("y")["second"].sum().astype(int).to_dict()
    if mine != {int(k): int(v) for k, v in second_nights.items()}:
        raise SystemExit("Second nights of back-to-backs: the count here differs from the count in the database.")
    print(f"Second nights of back-to-backs: {sum(mine.values()):,} team games, equal to the database's count in every season.")
    theirs = theirs.set_index(["y", "player_id"])["games"]
    team_games = team_games.set_index(["y", "team_id"])["games"]
    season = pg.groupby(["y", "player_id"]).agg(g=("game_id", "size"), pts=("pts", "sum"), mins=("min", "sum")).reset_index()
    season["ppg"] = season["pts"] / season["g"]
    by_player = {k: v for k, v in pg.groupby(["y", "player_id"])}

    def ranked(y: int, min_games: int) -> pd.DataFrame:
        s = season[(season["y"] == y) & (season["g"] >= min_games)]
        return s.sort_values(["ppg", "player_id"], ascending=[False, True])

    def top(y: int, min_games: int) -> pd.DataFrame:
        return ranked(y, min_games).head(STARS)

    def group(y: int, players) -> tuple[int, int]:
        """Games played and team games counted, added over a group of players."""
        seqs = [sequence(by_player[(y, p)], schedule, y)[0] for p in players]
        return sum(map(sum, seqs)), sum(map(len, seqs))

    years = sorted(int(y) for y in season["y"].unique())
    out = {"seasons": [label(y - 1) for y in years], "stars": STARS, "min_games": MIN_GAMES, "rows": [], "summary": []}
    checked = 0
    for y in years:
        other = {}
        for mg in (10, 41):                               # the same figure under two other minimums
            seqs = [sequence(by_player[(y, p)], schedule, y)[0] for p in top(y, mg)["player_id"]]
            other[mg] = sum(map(sum, seqs)) / sum(map(len, seqs))
        rows = []
        for r in top(y, MIN_GAMES).itertuples():
            seq, teams, second = sequence(by_player[(y, r.player_id)], schedule, y)
            played = sum(seq)
            if played != r.g or played != int(theirs[(y, r.player_id)]):
                raise SystemExit(f"{label(y - 1)} {names[r.player_id]}: {played} games here, "
                                 f"{int(theirs[(y, r.player_id)])} in marts.player_season.")
            if len(teams) == 1 and len(seq) != int(team_games[(y, teams[0])]):
                raise SystemExit(f"{label(y - 1)} {names[r.player_id]}: {len(seq)} team games counted, "
                                 f"{int(team_games[(y, teams[0])])} in marts.team_season.")
            m = mark(seq)
            if m.count("1") != played or len(m) != len(seq):
                raise SystemExit(f"{label(y - 1)} {names[r.player_id]}: played and missed do not add up.")
            checked += 1
            rows.append({"id": int(r.player_id), "name": names[r.player_id], "team": "/".join(abbr[(y, t)] for t in teams),
                         "ppg": round(float(r.ppg), 1), "mpg": round(float(r.mins / r.g), 1), "seq": m,
                         "b2": "".join("1" if v else "0" for v in second)})
        # most available first; level on that, the higher scorer first
        rows.sort(key=lambda r: (-r["seq"].count("1") / len(r["seq"]), -r["ppg"]))
        total = sum(len(r["seq"]) for r in rows)
        count = lambda ch: sum(r["seq"].count(ch) for r in rows)
        on_second = lambda kinds: sum(b == "1" and m in kinds for r in rows for m, b in zip(r["seq"], r["b2"]))
        order = ranked(y, MIN_GAMES)["player_id"]
        next_played, next_games = group(y, order.iloc[STARS:STARS + NEXT])
        wide_played, wide_games = group(y, order.iloc[STARS:STARS + WIDE])
        s = {"games": total, "played": count("1"), "short": count("a"), "mid": count("b"), "long": count("c"),
             "every": sum("a" not in r["seq"] and "b" not in r["seq"] and "c" not in r["seq"] for r in rows),
             "nine_in_ten": sum(r["seq"].count("1") / len(r["seq"]) >= 0.9 for r in rows),
             "mpg": round(sum(r["mpg"] for r in rows) / len(rows), 1),
             # the longest schedule of any team that season; a player who changed teams can have a longer row
             "team_games": int(team_games.loc[y].max()),
             "share_min10": round(other[10], 4), "share_min41": round(other[41], 4),
             # second nights of back-to-backs: games, games missed in an absence of 1-2, games missed at all
             "second": on_second("1abc"), "second_short": on_second("a"), "second_missed": on_second("abc"),
             "next_games": next_games, "next_played": next_played, "share_wide": round(wide_played / wide_games, 4)}
        out["rows"].append(rows)
        out["summary"].append(s)
        print(f"{label(y - 1)}: played {s['played'] / total:.1%} of {total:,} team games "
              f"(min 10 games: {other[10]:.1%}, min 41: {other[41]:.1%}); every game {s['every']}, nine in ten {s['nine_in_ten']}; "
              f"missed in absences of 1-2: {s['short'] / total:.1%}, 3-9: {s['mid'] / total:.1%}, 10+: {s['long'] / total:.1%}; "
              f"{s['mpg']} minutes a game; next {NEXT} scorers played {next_played / next_games:.1%}, next {WIDE} {wide_played / wide_games:.1%}; "
              f"second nights are {s['second'] / total:.1%} of games, missed in absences of 1-2 on {s['second_short'] / s['second']:.1%} of them "
              f"against {(s['short'] - s['second_short']) / (total - s['second']):.1%} of other nights")
    print(f"Checked {checked} player-seasons against marts.player_season and marts.team_season: all equal.")
    for name, part in ((f"First {EARLY} seasons", out["summary"][:EARLY]), (f"Last {LATE} seasons", out["summary"][-LATE:])):
        t = lambda key: sum(x[key] for x in part)
        print(f"{name}, added up: top {STARS} played {t('played') / t('games'):.1%}, next {NEXT} played {t('next_played') / t('next_games'):.1%}; "
              f"missed in absences of 1-2: {t('second_short') / t('second'):.1%} of second nights, "
              f"{(t('short') - t('second_short')) / (t('games') - t('second')):.1%} of other nights; "
              f"missed at all: {t('second_missed') / t('second'):.1%} of second nights, "
              f"{(t('games') - t('played') - t('second_missed')) / (t('games') - t('second')):.1%} of other nights")
    return out


if __name__ == "__main__":
    data = build(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DB)
    OUT.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {OUT.name}: {len(data['seasons'])} seasons, {OUT.stat().st_size / 1024:.0f} KB")
