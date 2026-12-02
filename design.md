# Design

How the dashboard looks: each screen as drawn, and the style rules every
chart follows. `/dashkit:design` draws the screens from `spec.md` and builds
`mockup.py`; `/dashkit:review-dashboard` checks the finished app against this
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
| 6. Back-to-back cost, road vs home | Bars, two bars (`ranked_bar`) | Two items compared | Road cost 3.2 pts (home 1.1); home cost 1.1 pts (road 3.2); back-to-backs per team 13.4 (22.2 in 1985-86) |
| 7. Shooting drop and scoring drop, road vs home | Two small bar charts (percentage points; points) | Different units, so they cannot share one chart | (Rest and schedule tiles above) |
| 8. Back-to-backs per team by season | Line (`trend_line`) | Change over time | (Rest and schedule tiles above) |
| 9, 10. Referee gap vs gap from luck alone (fouls, total points, home win share) | Three small bar charts, two bars each ("Referees", "Luck alone") | The gap only means something next to the luck bar | Fouls gap 0.90 (0.47 luck); points gap 1.48 (1.39); home win share gap 3.8 pp (3.5) |
| 11. Change since 1985-86 for the four areas | Ranked bars, three-pointer in the accent color (`ranked_bar`) | Items ranked by size; the highlight is the accent | Overview, one per area: three-point share 38.7% (3.8%); home win share 58.0% (65.4%); back-to-backs per team 13.4 (22.2); referee gap in fouls 0.90 (0.47 luck) |
| 12. Playoffs vs regular season, seven measures | Table (`st.dataframe`), game counts beside it | Exact values to look up | Home margin 3.8 (2.3); three-point share 36.1% (33.9%); fouls per game 42.4 (40.3); home win share 59.1% (57.3%) |

Two views pair two measures (questions 7, and 9 and 10). They use plain bars,
so no new chart type is added.

### Drawings

<One text wireframe per screen, with the framed question each section
answers and the chart chosen for it. Drawn with `/dashkit:design`.>

---

## Make it yours

<What your team made its own, and why, in a few sentences, in your own words. Written at the end of /dashkit:make-it-yours.>

---

## Style rules

These are the house style. Until Make it yours, change a rule only for a
reason the stakeholder gives; in Make it yours the look is the team's to
change, with this file updated in the same commit.

### Page

- Each screen opens with one sentence stating the main takeaway, then a row
  of three or four headline numbers (`charts.kpi_row`), each shown against a
  comparison: last year, a target, or the average.
- Then one section per framed question, in the order the stakeholder's
  decision needs them.
- Filters sit in the sidebar and apply to the whole screen. Their defaults
  show the most recent complete period.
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
  with separators (1,234); percentages to one decimal (12.3%).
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
