# Sample data: what each file is, and how to get it

Every file the animation samples need is in this folder, already built. You do
not need the NBA platform database to use them: it is a 3.8 GB file on Ming's
computer, too large for GitHub (100 MB a file at most), and it stays there.

None of these figures is in `spec.md` yet. A figure that moves into the real
dashboard needs the Spec Lead's OK and a reconciliation test first.

## Getting the files

**All of them, with the samples app** (needs Git and the project already
cloned):

    git fetch origin
    git switch ming-dashboard-samples
    streamlit run samples/animation_samples.py --server.address localhost

The app connects to the course database (Courtside Basketball) when it
starts, through `dashboard/db.py`, so it needs your own
`.streamlit/secrets.toml`, as the dashboard does: samples 1 to 7 read that
database live. Samples 8 to 15 read only this folder, so the files themselves
need no password.

**One file, without Git**: on GitHub, switch the branch menu to
`ming-dashboard-samples`, open `samples/data/`, click the file and use
"Download raw file". Or use its direct address:

    https://raw.githubusercontent.com/eschoenhals/wake-team-14-dashboard/ming-dashboard-samples/samples/data/<file name>

**Reading them in Python**:

    import json, pandas as pd
    history = pd.read_csv("samples/data/team_season_history.csv")
    hexes = pd.read_parquet("samples/data/player_hex.parquet")
    lead = json.load(open("samples/data/lead_safety.json", encoding="utf-8"))

The CSV files open in Excel. Parquet files need Python (pandas) or another
data tool. The JSON files are shaped for the sample pages; the build program
named for each says what is in them.

## The files

Two kinds:

- **Built**: written by a build program from the NBA platform database (and,
  for the team history, the course database too). Each build checks its
  numbers against the database's own tables and stops on a mismatch. To
  rebuild one you need the database: ask Ming.
- **Reference**: public lists typed or copied in by hand, each row with its
  source and the date it was read. They fill gaps the databases have. Do not
  rebuild them; correct them by hand and keep the source and date.

### Tables (one row is one thing)

| File | One row is | Rows | Seasons | Used by | Kind, and how to rebuild |
|---|---|---|---|---|---|
| `team_season_history.csv` | a franchise in a season: the name it played under, playoffs, Finals, title, and where each fact came from | 1,724 | 1946-47 to 2025-26 | sample 12 | Built from both databases and the reference lists: `python -m samples.build_team_race` |
| `player_seasons.parquet` | a player-season with 300+ shots: name, games, shots and the four zones' totals | 4,214 | 2010-11 on | sample 9 | Built: `python -m samples.build_player_mountain` |
| `player_hex.parquet` | a player-season in one hexagon of the court (1.5 ft): attempts `a`, makes `m`, points `p` | 581,662 | 2010-11 on | sample 9 | Built, same program |
| `player_arcs.parquet` | one real shot (150 a player-season, drawn at random keeping each zone's and result's share) | 632,077 | 2010-11 on | sample 9 | Built, same program |
| `team_seasons.parquet` | a team-season, offense or defense (`side`): name, games, shots, zone totals | 960 | 2010-11 on | sample 10 | Built: `python -m samples.build_team_mountain` |
| `team_hex.parquet` | a team-season-side in one hexagon: attempts, makes, points | 480,378 | 2010-11 on | sample 10 | Built, same program |
| `team_arcs.parquet` | one real shot (150 a team-season-side) | 144,000 | 2010-11 on | sample 10 | Built, same program |
| `career_reference.csv` | a player on a public list of career leaders (points, assists, rebounds: top 50; threes: top 250), with source and date | 405 | careers to the date read | sample 11 | Reference |
| `finals_reference.csv` | a season's champion and runner-up, as named that season | 80 | 1946-47 to 2025-26 | sample 12 | Reference |
| `playoff_teams_reference.csv` | a playoff team in one of the seven seasons neither database has | 64 | 7 seasons | sample 12 | Reference |
| `team_titles_reference.csv` | a franchise's total for one count (seasons, titles, conference titles, playoffs), Basketball-Reference, ABA removed | 225 | all | sample 12, as a check | Reference |

### Page files (shaped for one sample page)

| File | What it holds | Used by | How to rebuild |
|---|---|---|---|
| `shot_mountain.json` | the league's shots by hexagon and zone, each season, regular season and playoffs | sample 8 (and the builds for 9 and 10) | `python -m samples.build_shot_mountain` (run this one first) |
| `player_grid.json` | the larger hexagons, with the league counted in them | sample 9 | `python -m samples.build_player_mountain` |
| `stat_race.json` | running career totals for points, assists, rebounds and threes, season by season | sample 11 | `python -m samples.build_stat_race` |
| `team_race.json` | running totals of titles, conference titles and playoff appearances | sample 12 | `python -m samples.build_team_race` |
| `lead_safety.json` | for each season, leads by minutes left: how many, how many won; the fitted curve | sample 13 | `python -m samples.build_lead_safety` |
| `star_games.json` | the thirty top scorers each season, game by game: played or missed, and the season summary | sample 14 | `python -m samples.build_star_games` |
| `back_to_back.json` | second nights of back-to-backs: the cost to a team, who sat out, the same player, long absences | sample 15 | `python -m samples.build_back_to_back` |

Run every build from the project folder, in the `dashboard` conda
environment. Each opens the NBA platform database read-only and never writes
to it; `build_team_race` also reads the course database through
`dashboard/db.py`.

## Things to know

- The NBA platform database starts in 1996-97; shot locations are used from
  2010-11, the first season precise enough to draw. The course database runs
  1946-47 to 2022-23 and misses some seasons' games (see sample 12 in
  `samples/README.md`).
- What each figure means, how it was checked and what to watch for before
  quoting it is in `samples/README.md`, one section a sample.
- A file here is a snapshot: the date of the build is the date of its last
  commit. Rebuilding after the database changes can change the numbers.
