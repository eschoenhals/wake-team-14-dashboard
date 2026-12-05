# Animation samples

Experiments on the `ming-dashboard-samples` branch. They are not part of the
build and are not meant to merge into `main` as they are: an idea the team
likes goes through the Design Lead and into `design.md` first (or into Make it
yours at the end).

Run from the project folder:

    streamlit run samples/animation_samples.py --server.address localhost

| Sample | What the motion says | Would go on |
|---|---|---|
| 1. Opening | Each headline number runs from 1985-86 to today | Cover page or Overview tiles |
| 2. Three-pointer playback | Time: 100 shots fill up season by season | Three-pointer, question 1 |
| 3. Rest: sorting the games | Fair comparison: games sort road from home, rested from second night | Rest and schedule, question 6 |
| 4. Referees: the shuffle | Chance: deal the games out at random, then show the real referees | Referees, questions 9 and 10 |
| 5. Overview: the race | Change: four areas start level, one runs away | Overview, question 11 |
| 6. Playoffs: the switch | Difference: seven bars slide between regular season and playoffs | Playoffs, question 12 |

Rules every sample follows:

- It opens on its finished frame, which shows the figures in `spec.md`, and
  plays only when the viewer presses Play. Pause, replay and (where it helps)
  a slider are always there.
- Motion stands for something: time, a regrouping, or chance. Nothing moves
  for decoration.
- Viewers who ask their device for reduced motion get the finished frame.
- The referee sample never receives a name or an ID.

Files: `sample_data.py` (the numbers, from the team's database),
`check_numbers.py` (prints them beside the spec's figures:
`python -m samples.check_numbers`), `anim/` (one page per sample plus the
shared style and helpers), `animation_samples.py` (the app that shows them).

Two figures on screen are not in `spec.md` and would need the Spec Lead's OK
and a test before going further: "21 of 69 referees fall outside the band",
and the luck band itself (two luck-alone gaps either side of the season
average).

## Sample 7: the death of the mid-range (not in the spec)

A new story found while exploring the database. It needs the Spec Lead's OK and a
reconciliation test before it goes anywhere near the dashboard.

- Paint points come from `other_stats`, which starts in 1996-97 and covers about
  five games in six. Each season uses only the games that have them.
- Mid-range is not recorded. It is worked out as
  2 × (field goals made − threes made) − paint points.
- Paint points jump 7 a game from 2017-18 to 2018-19 (90.2 to 97.2) while the
  mid-range drops 4.9. That may be a change in how the paint was recorded; check it
  before quoting that single year.
- The note at 1997-98 (the three-point line moving back to full distance) is
  basketball history, not a figure from the database.

## Sample 8: the shot mountain, in 3D (not in the spec)

The same story as sample 7, told with every shot's real spot on the floor. A
column stands on each spot: its height is the shots a game taken there, its
color the points a shot from there is worth. As the seasons play, the mid-range
hills sink and a ridge rises along the arc, while one game's worth of real shots
flies to the hoop. Drag the court to turn it; "Top view" lays it flat.

It reads a different source from the other samples: the NBA platform database,
a local file that is opened read-only. The page never touches that file. It loads
`data/shot_mountain.json` (about 150 KB), which is rebuilt with

    python -m samples.build_shot_mountain

Things to know before quoting it:

- Regular seasons 2010-11 to 2025-26 only. Earlier shot locations are too rough
  to draw (about a quarter of them sit on one point under the hoop).
- The build stops unless its zone totals equal the database's own summary
  (`marts.shot_zones_league`): 112 season-zone totals, all equal.
- The columns hold 99.4% of the 3.29 million shots; the rest are from beyond
  40 feet or from spots with fewer than 200 shots in 16 seasons.
- Height is on a square-root scale, and the three to six columns right under
  the hoop are cut off at a fixed height (white ring). Both are said on screen.
- Color is pulled towards 1.0 point for spots with few shots, so a spot with
  thin evidence stays gray instead of flashing a strong color.
- The arcs start at real spots, and each zone and result (made, missed) has its
  true share of them. The height of the flight is drawn for illustration: the
  database records where a shot was taken, not its path. This is said on screen.
- Since 2020-21, tip-ins and putbacks are recorded exactly at the hoop (about
  2.7% of shots). They land in the cut-off column, so they do not move the picture.
- The figures are new and not in `spec.md`; they need the Spec Lead's OK and a
  reconciliation test before going further.

## Sample 9: one player's shot mountain (not in the spec)

Choose a player from the list above the picture (927 players; type to search).
The columns stand where that player shoots. Three buttons change what they show,
and the columns move from one shape to the other:

- **Player**: the share of the player's shots from each spot.
- **League**: the league's shape in the same season.
- **Difference**: the player's column minus the league's. A column stands where
  the player shoots more than the league; a pit sinks into the floor where less.

Play runs the player's seasons, each with 150 of the player's real shots flying
to the hoop. The side panel puts the player's share of shots in each zone beside
the league's.

The data comes from four small files in `data/` (about 3.6 MB together), rebuilt
with `python -m samples.build_player_mountain` after `build_shot_mountain`.
Building needs the `duckdb` package and the NBA platform database file; showing
the sample needs neither.

Things to know before quoting it:

- A season is included when the player took at least 300 shots in it: 4,214
  player-seasons from 2010-11 to 2025-26, 2.83 million shots.
- The build stops unless every player's zone totals equal the database's own
  summary (`marts.shot_zones_player`): 16,737 totals, all equal. Against the box
  score, the shot count is the same in 93% of player-seasons and never more than
  10 shots apart.
- Heights are shares of shots, not shots a game, so a player and the league can
  be compared. The scale is the same square root as sample 8.
- The spots are larger than in sample 8: 259 of them, each about 3 feet across
  (1.5 feet from centre to corner), against 574 of about 2 feet. One player's
  season is too few shots for the smaller ones: in a typical player-season 63%
  of them were empty and 48% of the rest held a single shot. With the larger
  spots those figures are 46% and 34%. The three-point line and the corners are
  drawn more coarsely as a result.
- The columns are still smoothed, once: each spot keeps half of its shots and
  shares the rest with the spots around it. Every spot the player shot from has
  a column; a spot with no shot can have a short one, from its neighbours.
- The hover box gives the real counts, unsmoothed: the shots from that spot, and
  the shots from that spot together with the ones around it, which is what the
  column is smoothed from.
- The league's shape is counted in the same larger spots and smoothed the same
  way (`data/player_grid.json`), so it is softer here than in sample 8.
- Color is the player's points per shot at the spot, pulled towards the league's
  figure for that spot with the weight of 25 shots. A spot the player rarely
  uses therefore shows the league's color.
- The headline and the sentence under the zones are written from the numbers:
  the zone where the player is furthest above the league, and the one furthest
  below.

## Sample 10: one team's shot mountain, at both ends (not in the spec)

Choose a team from the list above the picture (the thirty teams, by today's
name). Two sets of buttons change what the columns show, and the columns move
from one shape to the other:

- **Offense / Defense**: the shots the team took, or the shots its opponents
  took against it. A shot's defending team is the other team in the game.
- **Team / League / Difference**: as in sample 9. In Difference a column stands
  where the share of shots is above the league's and a pit sinks where it is
  below.

Play runs the sixteen seasons without stopping, each with 150 real shots flying
to the hoop. A season the team played under an earlier name (New Jersey Nets,
Charlotte Bobcats, New Orleans Hornets, Los Angeles Clippers) shows that name.

The data comes from three small tables in `data/` (about 1.8 MB together),
rebuilt with `python -m samples.build_team_mountain` after `build_shot_mountain`.

Things to know before quoting it:

- Every team's every regular season from 2010-11 to 2025-26: 480 team-seasons,
  each at both ends. A team-season is about 6,900 shots at each end (5,086 to
  7,739), so no minimum is needed.
- The build stops unless every zone total equals the database's own summary
  (`marts.shot_zones_team`): 3,840 totals, all equal. It also stops unless each
  season's shots, added over the teams, are the league's, at both ends.
- Against the box score the shot count is the same in 72% of team-seasons and
  never more than 33 shots apart (about half a percent of a season).
- The spots are the small ones of sample 8 (574 of about 2 feet): in a typical
  team-season 13% of them are empty, against 63% for a player.
- The columns are smoothed once, as in sample 9, and the hover box gives the
  real counts for the spot and for the spot with the ones around it. The
  league's shape is smoothed the same way, so it is a little softer than in
  sample 8.
- In Difference, a difference under 0.6 feet of column is left flat. One
  season's chance alone moves a column by about 0.3 feet, so smaller
  differences would be speckle, not a team's habits. The 0.3 is an estimate
  from the shot counts, not a tested figure; this matters most on Defense,
  where teams differ from the league far less than on Offense.
- Color is points per shot at the spot, pulled towards the league's figure for
  that spot with the weight of 25 shots.
- The headline and the sentence under the zones are written from the numbers:
  the zone furthest above the league, and the one furthest below.

Samples 8, 9 and 10 share one drawing helper, `anim/mountain3d.js`. A sample asks for
it with a first line `<!-- needs: mountain3d.js -->`; `page_builder.py` puts the
page together.
