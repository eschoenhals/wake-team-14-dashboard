# Design

How the dashboard looks: each screen as drawn, and the style rules every
chart follows. `/dashkit:design` draws the screens from `spec.md` and builds
`mockup.py` (removed in #28 once the app was built);
`/dashkit:review-dashboard` checks the finished app against this
file. The rules live in code in `dashboard/charts.py` and
`.streamlit/config.toml`; change a rule here and there together. Once the
dashboard is finished, the team makes the look its own in Make it yours
(`/dashkit:make-it-yours`).

---

## Screens

### Charts and tiles

| Question | Chart | Why | Tiles (against a comparison) |
|---|---|---|---|
| 1. Three-point share by season | Line (`trend_line`) | Change over time | Three-point share 38.7% (3.8% in 1985-86); more-threes win share 51.9% (50%); better-shooting win share 70.7% (50%) |
| 2, 3. Win share of the team with more threes; of the team shooting threes better | Percent bars, two bars (`ranked_bar(kind="percent")`) | Shares; bars start at zero, so 50% (a coin flip) is easy to see | (Three-pointer tiles above) |
| 4. Home win share by season | Line (`trend_line`) | Change over time | Home win share 58.0% (65.4% in 1985-86); home margin 2.5 pts (2.3, the 10-season average) |
| 5. Home margin, 2022-23 | Tile only | A single number; a chart would add nothing | (Home court tiles above) |
| 6. Back-to-back cost, road vs home | Bars, two bars (`ranked_bar`) | Two items compared | Road cost 3.2 pts (home 1.1); road shooting drop 0.9 pp (home 0.3); back-to-backs per team 13.4 (22.2 in 1985-86) |
| 7. Shooting drop and scoring drop, road vs home | Two small bar charts (percentage points; points) | Different units, so they cannot share one chart | (Rest and schedule tiles above) |
| 8. Back-to-backs per team by season | Line (`trend_line`) | Change over time | (Rest and schedule tiles above) |
| 9, 10. Referee gap vs gap from luck alone (fouls, total points, home win share) | Three small bar charts, two bars each ("Referees", "Luck alone") | The gap only means something next to the luck bar | Fouls gap 0.90 (0.47 luck); points gap 1.48 (1.39); home win share gap 3.8 pp (3.5) |
| 11. Change since 1985-86 for the four areas | Ranked bars, three-pointer in the accent color (`ranked_bar`) | Items ranked by size; the highlight is the accent | Overview, one per area: three-point share 38.7% (3.8%); home win share 58.0% (65.4%); back-to-backs per team 13.4 (22.2); referee gap in fouls 0.90 (0.47 luck) |
| 12. Playoffs vs regular season, seven measures | Animated bars (Make it yours; replaced the table), game counts in the caption | Seven bars that slide between regular season and playoffs | Home margin 3.8 (2.3); three-point share 36.1% (33.9%); fouls per game 42.4 (40.3); home win share 59.1% (57.3%) |

Two views pair two measures (questions 7, and 9 and 10). They use plain bars,
so no new chart type is added.

### Drawings

Numbers below are the spec's figures; the app computes every headline from
the data. In every season trend, unusual seasons (1998-99, 2011-12, 2019-20,
2020-21) carry a labeled marker, and 2012-13 is a gap. The sidebar on every
screen lists the screens, the cover first (Make it yours replaced the Overview
with the cover, which carries its takeaway and its chart).

### Overview (no filters)

Make it yours moved this screen's takeaway and ranked bars onto the cover page
(`views/cover.py`) and removed the screen. Its drawing stays as the plan.

```
+---------+----------------------------------------------------------------+
| SIDEBAR | Takeaway: The three-pointer has changed the game most: its     |
| Screens |   share of shots is up 931% since 1985-86.                     |
| > Overv.|                                                                |
|   Three |  [Three-pointer] [Home court]  [Rest]        [Referees]        |
|   Home  |   38.7%           58.0%         13.4 back-    0.90 fouls/game  |
|   Rest  |   vs 3.8% in     vs 65.4% in    to-backs      gap between      |
|   Refs  |   1985-86        1985-86        per team      referees         |
|   Playof|                                 vs 22.2       vs 0.47 luck     |
|         |                                                                |
|         | Headline: Three-point share changed most (+931%); the other    |
|         |   three areas changed -11% to -40%                             |
|         | Caption: change from 1985-86 to 2022-23, regular season       |
|         | Q11  ranked bars, three-pointer in the accent color:           |
|         |   Three-point share        ################################ +931%|
|         |   Home win share           ##                          -11%    |
|         |   Fouls per game           ###                         -21%    |
|         |   Back-to-backs per team   #####                       -40%    |
+---------+----------------------------------------------------------------+
```

Sections: Q11, ranked bars. The four tiles carry equal weight; only the
chart highlights the three-pointer.

### Three-pointer (filter: season range)

```
+---------+----------------------------------------------------------------+
| SIDEBAR | Takeaway: Threes are now 38.7% of shots, up from 3.8%, and the |
| Season  |   team that shoots them better wins far more often.            |
| range   |                                                                |
| [1985-86|  [Three-point share] [More-threes win] [Better-shooting win]  |
|  ----   |   38.7%              51.9%              70.7%                  |
|  2022-23|   vs 3.8% 1985-86    vs 50%             vs 50%                 |
|         |                                                                |
|         | Headline: Three-point share rose from 3.8% to 38.7% and        |
|         |   slipped in 2022-23 from 39.9% the season before              |
|         | Caption: threes attempted / all shots, both teams, by season   |
|         | Q1   line, one point per season, markers on unusual seasons,   |
|         |      gap at 2012-13                                            |
|         |                                                                |
|         | Headline: The better three-point shooter wins 70.7% of games;  |
|         |   the team taking more threes wins 51.9%                       |
|         | Caption: 2022-23; ties on the measure left out (1,177 and 1,216|
|         |   games)                                                       |
|         | Q2, Q3  percent bars from zero:                                |
|         |   Team shooting threes better  ################### 70.7%      |
|         |   Team taking more threes      ##########          51.9%      |
+---------+----------------------------------------------------------------+
```

The slider changes the line and the title and caption above it; the takeaway, tiles and bars stay on 2022-23.
The "slipped" words show only when a rising range ends on a season below the one before.
The shot mountain's frame (Make it yours) takes the page's own height, so nothing is cut off.

### Home court (filter: season range)

```
+---------+----------------------------------------------------------------+
| SIDEBAR | Takeaway: Home teams won 58.0% of games in 2022-23, down from  |
| Season  |   65.4% in 1985-86; home is worth 2.5 points.                  |
| range   |                                                                |
| [slider]|  [Home win share]          [Home margin]                       |
|         |   58.0%                     2.5 points                         |
|         |   vs 65.4% in 1985-86       vs 2.3, 10-season average          |
|         |                                                                |
|         | Headline: The home edge has shrunk from 65.4% to 58.0%         |
|         | Caption: games won by the home team / all games, by season     |
|         | Q4   line, axis from 50%, markers on unusual seasons, gap at   |
|         |      2012-13                                                   |
|         |                                                                |
|         | Headline: Playing at home was worth 2.5 points in 2022-23      |
|         | Caption: average home points minus road points, 1,230 games    |
|         | Q5   the tile above only; no chart                             |
+---------+----------------------------------------------------------------+
```

The slider changes the line and the title and caption above it; the takeaway, tiles and margin section stay on 2022-23.

### Rest and schedule (filter: season range)

```
+---------+----------------------------------------------------------------+
| SIDEBAR | Takeaway: A back-to-back costs a road team 3.2 points and a    |
| Season  |   home team 1.1, and the league already plays fewer of them.   |
| range   |                                                                |
| [slider]|  [Road cost (pts)][Road shoot drop][Back-to-backs per team]    |
|         |   3.2 points      0.9 pct points    13.4 per 82 games          |
|         |   vs home 1.1     vs home 0.3       vs 22.2 in 1985-86         |
|         |                                                                |
|         | Headline: On the second night, road teams lose 3.2 points,     |
|         |   home teams 1.1                                               |
|         | Caption: 2022-23; rested minus back-to-back margin (238 road,  |
|         |   163 home back-to-back games)                                 |
|         | Q6   bars: Road ##### 3.2   Home ## 1.1                        |
|         |                                                                |
|         | Headline: On the second night, road teams shoot 0.9 percentage |
|         |   points worse and score 0.7 fewer points; home teams, 0.3 and |
|         |   0.9                                                          |
|         | Caption: 2022-23; compared like for like (road with road)      |
|         | Q7   two small bar charts side by side:                        |
|         |   Shooting drop (pct points): Road 0.9, Home 0.3               |
|         |   Scoring drop (points):      Road 0.7, Home 0.9               |
|         |                                                                |
|         | Headline: Back-to-backs fell from 22.2 to 13.4 per team        |
|         | Caption: team games the day after a game / all x 82, by season |
|         | Q8   line, markers on unusual seasons, gap at 2012-13          |
+---------+----------------------------------------------------------------+
```

The slider changes the line and the title and caption above it; the takeaway, tiles and bars stay on 2022-23.

### Referees (no filters)

```
+---------+----------------------------------------------------------------+
| SIDEBAR | Takeaway: Referees differ clearly more than luck alone in      |
| (no     |   fouls called, but barely more in total points or home win    |
| filters)|   share.                                                       |
|         |                                                                |
|         |  [Fouls gap]        [Points gap]       [Home win share gap]    |
|         |   0.90 per game      1.48 per game      3.8 percentage points  |
|         |   vs 0.47 luck       vs 1.39 luck       vs 3.5 luck            |
|         |                                                                |
|         | Headline: Referees differ by 0.90 fouls a game; luck alone     |
|         |   would give 0.47                                              |
|         | Caption: 2018-19 to 2022-23, 69 referees, no names shown       |
|         | Q9   two small bar charts side by side, two bars each:         |
|         |   Fouls per game:  Referees 0.90, Luck alone 0.47              |
|         |   Total points:    Referees 1.48, Luck alone 1.39              |
|         |                                                                |
|         | Headline: Home win share differs by 3.8 percentage points      |
|         |   between referees; luck alone would give 3.5                  |
|         | Q10  small bar chart: Referees 3.8, Luck alone 3.5             |
+---------+----------------------------------------------------------------+
```

No referee's name or ID appears anywhere on this screen.

### Playoffs (no filters)

```
+---------+----------------------------------------------------------------+
| SIDEBAR | Takeaway: Playoff teams take more threes, foul more, score     |
| (no     |   less and gain more from home court than in the regular       |
| filters)|   season.                                                      |
|         |                                                                |
|         |  [Home margin] [Three-pt share] [Fouls/game] [Home win share]  |
|         |   3.8 points    36.1%            42.4         59.1%            |
|         |   vs 2.3        vs 33.9%         vs 40.3      vs 57.3%         |
|         |   (each against the regular season)                            |
|         |                                                                |
|         | Headline: Home margin is 3.8 points in the playoffs, 2.3 in    |
|         |   the regular season                                           |
|         | Caption: names the seven measures below; 2013-14 to 2022-23;   |
|         |   11,979 regular-season and 838 playoff games; 168 playoff     |
|         |   games are from the two COVID seasons                         |
|         | Q12  animation, regular season then playoffs, seven bars:      |
|         |   Three-point share, more-threes win share, better-shooting    |
|         |   win share, home win share, home margin, fouls per game,      |
|         |   total points per game                                        |
+---------+----------------------------------------------------------------+
```

Framed question coverage: Q1 Three-pointer; Q2, Q3 Three-pointer; Q4, Q5
Home court; Q6, Q7, Q8 Rest and schedule; Q9, Q10 Referees; Q11 Overview;
Q12 Playoffs.

---

## Make it yours

We made the dashboard open like a briefing and added motion where it helps a
reader see change. What we did:

- **A cover page that opens the app.** It shows the database's name, the main
  takeaway ("The three-pointer has changed the game most: its share of shots
  is up 931% since 1985-86") with the ranked bars that show it, an animation of
  the four headline numbers running from 1985-86 to today, and the
  commissioner's brief word for word. It replaced the Overview screen, whose
  takeaway and bars it now carries.
  Each of the four cards states a one-line answer ("Shooting threes well wins
  more than taking more (2022-23)", "The home edge has shrunk", "A back-to-back
  costs road teams 3.2 points (2022-23)", "Foul calls vary by referee but winners barely do"),
  and the change bars are ordered by size of change, up or down.
- **Playoffs, in motion.** The table gave way to an animation of the same seven
  measures sliding between the regular season and the playoffs, under the same
  headline and caption.
- **The shot mountain on Three-pointer.** A 3D view of where the league shoots,
  season by season. Its title gives its seasons (2010-11 to 2025-26) because the
  season range slider does not change it.
- **An Explore screen**, kept apart from the answers, with two stories beyond
  the brief: one player's shot mountain (with a player picker) and a race of the
  twenty highest career totals.
- **A new way to write a change:** +931%, -11%, a whole percent with its sign,
  for the bars that rank how much each area has changed.

The animations come from Ming's samples. The cover and Playoffs animations take
their numbers from the dashboard's own functions, so they match every tile and
table. The shot mountain and the Explore stories read prebuilt files from a
second database: they are not in the spec and are not reconciled to the team's
database. Each animation opens on its finished frame and plays when the viewer
presses Play.

---

## Style rules

These are the house style. Until Make it yours, change a rule only for a
reason the stakeholder gives; in Make it yours the look is the team's to
change, with this file updated in the same commit.

### Page

- Each screen opens with one sentence stating the main takeaway, then a row
  of three or four headline numbers (`charts.kpi_row`), each shown against a
  comparison: last year, a target, or the average. Home court is the exception,
  with two: its drawing has no third figure.
- A long headline number ("3.8 percentage points") wraps between words, never
  cut off; headline numbers shrink a little on narrower screens (`charts.kpi_row`).
- Then one section per framed question, in the order the stakeholder's
  decision needs them.
- Filters sit in the sidebar and apply to the whole screen. Their defaults
  show the most recent complete period. The season range slider is the
  exception: as `spec.md` sets out, it changes only the season trend and its
  headline and caption.
- The cover page, where the app opens, is the exception to the rules above:
  it shows the database's name and the stakeholder brief, word for word, and
  needs no takeaway, headline numbers, or filters. How it looks is the
  team's, from Make it yours.

### Choosing a chart

| The question compares | Chart | Helper |
|---|---|---|
| Items ranked by size | Horizontal bars, largest at the top | `charts.ranked_bar` |
| Change over time | A line | `charts.trend_line` |
| Shares of a whole (up to five parts) | Horizontal bars of percentages, not a pie | `charts.ranked_bar(kind="percent")` |
| Exact values someone will look up | A table | `st.dataframe` |

Anything else (a distribution, two measures against each other): agree on
the chart with the team before building it, and add a row here.

### Words

- Every section's headline states its takeaway with the number, computed
  from the data: "The South earns 35% of sales", not "Sales by region"
  (`charts.headline`).
- Under the headline, one caption: the metric, its period, and its filters,
  as `spec.md` defines them.
- Labels in plain words, never column names: "Revenue", not
  `total_revenue`. Sentence case.

### Numbers

- Money in whole dollars ($1,234), with cents under $10 ($5.65); counts
  with separators (1,234); percentages to one decimal (12.3%). Two exceptions:
  a change since an earlier season is a whole percent with its sign (+931%),
  and the coin-flip comparison is written 50%.
- Bars start at zero.

### Color

- One accent color for what the headline is about; neutral gray for
  everything else; red only for a loss or a miss.
- A category keeps the same color on every chart.
- Color never carries a meaning alone: the headline or a label says it too.
- Nothing decorative: no 3-D, no background images, gridlines only where
  reading a value needs them.

### When there is nothing to show

- A filter that leaves no rows shows a short note (`charts.nothing_to_show`)
  in place of an error or an empty chart.
