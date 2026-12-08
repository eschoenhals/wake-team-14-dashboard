# Roadmap

Phases in critical-path order: each one needs the one before it. Every task
is a GitHub Issue small enough to finish in one fresh session, with its
acceptance criteria and the tests that prove it.

| Phase | Goal | Issues |
|---|---|---|
| 1. Data connection | The app reads the team's database, locally and on Community Cloud | |
| 2. Data layer | Every metric in the spec has a tested function in `dashboard/metrics.py` | |
| 3. Views | Each stakeholder question has a screen section that answers it, built as `design.md` draws it | |
| 4. Filters | The interactions the spec lists work, and the numbers still reconcile | |
| 5. Polish and deploy | The app follows every rule in `design.md`; `mockup.py` is gone; the live app link is in the README | |
| 6. Make it yours | The team makes the dashboard its own, starting from a cover page; every test still passes. | |

## Critical path

<Which Issues block which; filled in from the spec.>

---

## Dashboard review

When the dashboard is finished, a Pitch Lead (or the Pitch Lead side-quest holder) runs the final review. Each fix
becomes a GitHub Issue labeled `phase-1` through `phase-6`, for the phase it
belongs to, and each review adds one line below.

<Filled in by /dashkit:review-dashboard: one line per review, "- YYYY-MM-DD: fixes in #n, #n".>

---

## Task draft

| # | Phase | Task | AC IDs / task criteria | Tests that prove it | Depends on | Assignee |
|---|---|---|---|---|---|---|
| T1 | 1 | Connect to the database and publish a hello-world page | Task criteria: the page shows the database name locally; the same page is live on Community Cloud | Tests: none new; the full suite stays green | — | mingchen-analytics |
| T2 | 2 | Three-point share by season, unusual seasons flagged, 2012-13 a gap | AC-1, AC-6 | `test_three_point_share_reconciles`, `test_ac1_three_point_share_1985_and_2022`, `test_ac6_unusual_seasons_flagged_2012_gap` | T1 | mingchen-analytics |
| T3 | 2 | More-threes and better-shooting win shares, 2022-23 | AC-3, AC-4 | `test_win_shares_reconcile`, `test_ac3_more_threes_51_9_of_1177`, `test_ac4_better_shooting_70_7_of_1216` | T1 | jacksonboake561 |
| T4 | 2 | Home win share by season; home margin | AC-5, AC-7 | `test_home_court_reconciles`, `test_ac5_home_win_share_1985_and_2022`, `test_ac7_home_margin_2_5_over_1230` | T2 | mingchen-analytics |
| T5 | 2 | Rest table (one row per team per game) and back-to-back cost | AC-8 | `test_back_to_back_cost_reconciles`, `test_ac8_cost_road_3_2_home_1_1` | T1 | jacksonboake561 |
| T6 | 2 | Shooting drop and scoring drop on back-to-backs | AC-9 | `test_drops_reconcile`, `test_ac9_shooting_and_scoring_drop` | T5 | mingchen-analytics |
| T7 | 2 | Back-to-backs per team by season | AC-10 | `test_back_to_backs_reconcile`, `test_ac10_back_to_backs_22_2_to_13_4` | T2, T5 | jacksonboake561 |
| T8 | 2 | Referee gaps (fouls, points, home win share) and the luck-alone gap | AC-11, AC-12 | `test_referee_gaps_reconcile`, `test_ac11_gap_fouls_and_points`, `test_ac12_gap_home_win_share` | T1 | mingchen-analytics |
| T9 | 2 | Fouls per game by season; change since 1985-86 for the four areas | AC-15 | `test_fouls_per_game_reconciles`, `test_ac15_change_since_1985` | T2, T4, T7 | jacksonboake561 |
| T10 | 2 | Playoffs vs regular season: seven measures and game counts | AC-16, AC-17 | `test_playoff_comparison_reconciles`, `test_ac16_playoff_vs_regular_values`, `test_ac17_game_counts_and_covid_note` | T3, T4 | eschoenhals |
| T11 | 3 | Six-screen sidebar, opening on Overview | Task criteria: the sidebar lists the six screens in design order; the app opens on Overview | Tests: none new; the full suite stays green | T1 | benrothstein30 |
| T12 | 3 | Three-pointer screen (`design.md` § Three-pointer) | AC-1, AC-3, AC-4, AC-6 | `test_ac1_three_pointer_screen_shows_share`, `test_ac3_three_pointer_screen_more_threes`, `test_ac4_three_pointer_screen_better_shooting`, `test_ac6_three_pointer_trend_marks_unusual` | T2, T3, T11 | maxmakowski |
| T13 | 3 | Home court screen (`design.md` § Home court) | AC-5, AC-6, AC-7 | `test_ac5_home_court_screen_win_share`, `test_ac6_home_court_trend_marks_unusual`, `test_ac7_home_court_screen_margin` | T4, T10, T11 | benrothstein30 |
| T14 | 3 | Rest and schedule screen (`design.md` § Rest and schedule) | AC-6, AC-8, AC-9, AC-10 | `test_ac6_rest_trend_marks_unusual`, `test_ac8_rest_screen_cost`, `test_ac9_rest_screen_drops`, `test_ac10_rest_screen_back_to_backs` | T5, T6, T7, T11 | maxmakowski |
| T15 | 3 | Referees screen (`design.md` § Referees) | AC-11, AC-12, AC-13 | `test_ac11_referees_screen_gaps`, `test_ac12_referees_screen_home_win_gap`, `test_ac13_no_referee_names_on_screen` | T8, T11 | benrothstein30 |
| T16 | 3 | Playoffs screen (`design.md` § Playoffs) | AC-16, AC-17 | `test_ac16_playoffs_screen_table`, `test_ac17_playoffs_screen_game_counts` | T10, T11 | maxmakowski |
| T17 | 3 | Overview screen (`design.md` § Overview) | AC-14, AC-15 | `test_ac14_overview_first_with_four_headlines`, `test_ac15_overview_changes_and_highlight` | T8, T9, T11 | benrothstein30 |
| T18 | 4 | Season range slider on Three-pointer | AC-2 | `test_ac2_three_pointer_slider_keeps_2022_figures` | T12 | maxmakowski |
| T19 | 4 | Season range slider on Home court and Rest and schedule | AC-2 | `test_ac2_home_court_slider_keeps_2022_figures`, `test_ac2_rest_slider_keeps_2022_figures` | T13, T14, T18 | eschoenhals |
| T20 | 5 | Style-rule pass on every screen | Task criteria: every style rule in `design.md` holds; a filter that leaves no rows shows the "nothing to show" note | Tests: none new; the full suite stays green | T15, T16, T17, T19 | eschoenhals |
| T21 | 5 | Delete `mockup.py`, final deploy, live link in README | Task criteria: `mockup.py` is gone; the README's live link opens the app | Tests: none new; the full suite stays green | T20 | eschoenhals |
| T22 | 6 | Make it yours | Task criteria: `## Make it yours` in `design.md` on `main` says what the team made its own; the app opens on a cover page with the database's name and the stakeholder brief, word for word; the full suite passes | Any new number on screen gets a reconciliation test; the full suite stays green | T20, T21 | benrothstein30 |

Files: data tasks touch `dashboard/metrics.py` and one test file per area (`tests/test_<area>.py`); screen tasks touch `views/<screen>.py` and `streamlit_app.py`.
