# Spec

## Stakeholder and decision

**Reader:** Jordan Ellis, Commissioner, Courtside Basketball.

**Occasion:** the preseason planning meeting with league leadership.

**Decision:** which one of four areas to recommend as the league's main focus
for the coming season: the style of play it promotes (the three-pointer), the
home-arena experience, the way it builds the schedule (rest between games), or
the way it manages officiating.

**What the dashboard must do for that decision:** first, give a clear answer to
the brief's question on each of the four areas, with equal weight. Second, and
more lightly, point out which area has changed the most over time, as a sign of
where the game is heading. Jordan makes the pick.

**Constraint:** the numbers have to tie out. Every figure is traceable to the
game records, and unusual seasons are called out.

## Framed questions

**Three-pointer** (brief: how has it changed our game, and is leaning on it
actually a way to win?)

1. How has the share of shots taken from three changed each season since
   1985-86, and is it still rising?
2. In today's game, how often does the team that takes more threes win?
3. In today's game, how often does the team that makes a higher percentage of
   its threes win?

**Home court** (brief: how much is playing at home really worth, and is that
edge holding up?)

4. What share of games has the home team won each season since 1985-86, and is
   that edge shrinking?
5. In today's game, how many points is playing at home worth?

**Rest and the schedule** (brief: when teams play on little rest, how much does
the quality of their play suffer?) "Little rest" means the second night of a
back-to-back: a game the day after the team's previous game.

6. In today's game, how many points does a team lose on the second night of a
   back-to-back, compared with when it is rested? Road games are compared with
   road games, and home games with home games.
7. In today's game, how much worse do teams shoot and score on those nights,
   compared like for like?
8. How many back-to-backs does a team play per season, and is the league
   already reducing them?

**Referees** (brief: does it matter who officiates a game, in how it gets called
or who comes out ahead?)

9. In today's game, how much do fouls called and total points scored differ
   from one referee to another, beyond what luck would produce?
10. In today's game, does the home team's win share differ between referees by
    more than luck alone would produce?

**Direction of the game** (the decision: where to focus) A light highlight that
supports the four answers and does not compete with them.

11. Which of the four areas has changed the most since 1985-86, or since its
    records begin if that is later?

## Metric definitions

**Today's game** means the most recent season on file, 2022-23. The referee
questions (9 and 10) are the exception: they use the last five seasons, 2018-19
to 2022-23, because one season gives each referee too few games to judge.

**Every metric** uses regular-season games only (`season_type = 'Regular
Season'`). A season is named by the year it starts, the last four digits of
`season_id` (2022 is 2022-23).

**Unusual seasons** are marked on every season trend: 1998-99 and 2011-12
(shortened), 2019-20 and 2020-21 (COVID). 2012-13 has no regular-season games on
file and shows as a gap.

| Metric | Formula | Granularity | Filters | Source |
|---|---|---|---|---|
| Three-point share (question 1) | Threes attempted by both teams ÷ all shots attempted by both teams | One row per season | 1985-86 to 2022-23 | `game`: `fg3a_home`, `fg3a_away`, `fga_home`, `fga_away` |
| More-threes win share (question 2) | Games won by the team that attempted more threes ÷ games counted | One row for the season | 2022-23; games where both teams attempted the same number are left out | `game`: `fg3a_home`, `fg3a_away`, `wl_home` |
| Better-shooting win share (question 3) | Games won by the team with the higher threes made ÷ threes attempted, over games counted | One row for the season | 2022-23; games where the two percentages are equal are left out | `game`: `fg3m_home`, `fg3m_away`, `fg3a_home`, `fg3a_away`, `wl_home` |
| Home win share (question 4) | Games won by the home team ÷ all games | One row per season | 1985-86 to 2022-23 | `game`: `wl_home` |
| Home margin (question 5) | Average of home points minus road points | One row for the season | 2022-23 | `game`: `pts_home`, `pts_away` |
| Back-to-back cost (question 6) | Average point margin when rested minus average point margin on the second night of a back-to-back | One row per venue (road, home), from one row per team per game | 2022-23; each team's first game of the season is left out | `game`: `game_date`, `team_id_home`, `team_id_away`, `pts_home`, `pts_away` |
| Shooting drop (question 7) | Shots made ÷ shots attempted when rested, minus the same on the second night of a back-to-back, in percentage points | One row per venue (road, home), from one row per team per game | Same as back-to-back cost | `game`: `game_date`, `team_id_home`, `team_id_away`, `fgm_home`, `fgm_away`, `fga_home`, `fga_away` |
| Scoring drop (question 7) | Average points scored when rested minus average points scored on the second night of a back-to-back | One row per venue (road, home), from one row per team per game | Same as back-to-back cost | `game`: `game_date`, `team_id_home`, `team_id_away`, `pts_home`, `pts_away` |
| Back-to-backs per team (question 8) | Team games played the day after that team's previous game ÷ all team games × 82 | One row per season, from one row per team per game | 1985-86 to 2022-23 | `game`: `game_date`, `team_id_home`, `team_id_away` |
| Referee gap, fouls (question 9) | Each referee's average difference from the season average in fouls per game (both teams); the gap is the standard deviation of those averages across referees | One row per referee, summarized to one row | 2018-19 to 2022-23; games listing exactly three officials; referees with at least 100 such games | `game`: `pf_home`, `pf_away`; `officials`: `game_id`, `official_id` |
| Referee gap, total points (question 9) | Same method, for total points per game (both teams) | One row per referee, summarized to one row | Same as referee gap, fouls | `game`: `pts_home`, `pts_away`; `officials`: `game_id`, `official_id` |
| Referee gap, home win share (question 10) | Same method, for the share of games the home team won, in percentage points | One row per referee, summarized to one row | Same as referee gap, fouls | `game`: `wl_home`; `officials`: `game_id`, `official_id` |
| Gap from luck alone (questions 9 and 10) | Square root of the average, across referees, of (variance of the single-game differences from the season average ÷ that referee's games) | One row per referee gap | Same as referee gap, fouls | Same as the referee gap it sits beside |
| Fouls per game (question 11) | Average of fouls called on both teams | One row per season | 1985-86 to 2022-23 | `game`: `pf_home`, `pf_away` |
| Change since 1985-86 (question 11) | (2022-23 value − 1985-86 value) ÷ 1985-86 value | One row per area | Three-point share, home win share, back-to-backs per team, fouls per game | The season rows of those four metrics |

Season averages in the referee metrics are taken over the games that list
exactly three officials. Fouls per game shows how the game is called over time;
it is not the effect of any referee, because officials' names are not on file
that far back.

## Data sources

| Table | Granularity | Columns used |
|---|---|---|
| `game` | One row per game | `game_id`, `season_id`, `season_type`, `game_date`, `team_id_home`, `team_id_away`, `wl_home`, `pts_home`, `pts_away`, `fgm_home`, `fgm_away`, `fga_home`, `fga_away`, `fg3m_home`, `fg3m_away`, `fg3a_home`, `fg3a_away`, `pf_home`, `pf_away` |
| `officials` | One row per official per game (count distinct officials) | `game_id`, `official_id` |

**Coverage:** 2022-23 has 1,230 regular-season games. From 2018-19 to 2022-23
there are 5,829, of which 5,292 list exactly three officials.

## Screens and interactions

The dashboard opens on the Overview. Each area then has its own screen.

| Screen | Framed questions | What the reader learns | Filters |
|---|---|---|---|
| Overview | 11, plus the headline answer for each of the four areas | The four answers with equal weight, and a light highlight on the area that has changed the most | None |
| Three-pointer | 1, 2, 3 | How far the three-pointer has gone, and whether leaning on it wins | Season range |
| Home court | 4, 5 | What playing at home is worth, and whether the edge is fading | Season range |
| Rest and schedule | 6, 7, 8 | What a back-to-back costs, and whether the league is already reducing them | Season range |
| Referees | 9, 10 | Whether it matters who officiates | None |

**Season range** is a slider with a first and a last season. It starts on the
full range, 1985-86 to 2022-23, and changes only the season trend on that screen
(questions 1, 4 and 8). The "today's game" figures stay on 2022-23 wherever the
slider is set.

Every season trend marks the unusual seasons that fall inside the chosen range
and shows 2012-13 as a gap.

## Acceptance criteria

## Out of scope

- Naming individual referees. The dashboard shows how widely referees differ,
  never who they are: the app is public and much of the difference is luck.
- Analysis of referee crews. The same three officials rarely work together
  twice, so crews cannot be judged fairly.
