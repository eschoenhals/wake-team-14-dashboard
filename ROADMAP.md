# Roadmap

Phases in critical-path order: each one needs the one before it. Every task
is a GitHub Issue small enough to finish in one fresh session, with its
acceptance criteria and the tests that prove it.

| Phase | Goal | Issues |
|---|---|---|
| 1. Data connection | The app reads the team's database, locally and on Community Cloud | #8 |
| 2. Data layer | Every metric in the spec has a tested function in `dashboard/metrics.py` | #9, #10, #11, #12, #13, #14, #15, #16, #17 |
| 3. Views | Each stakeholder question has a screen section that answers it, built as `design.md` draws it | #18, #19, #20, #21, #22, #23, #24 |
| 4. Filters | The interactions the spec lists work, and the numbers still reconcile | #25, #26 |
| 5. Polish and deploy | The app follows every rule in `design.md`; `mockup.py` is gone; the live app link is in the README | #27, #28 |
| 6. Make it yours | The team makes the dashboard its own, starting from a cover page; every test still passes. | #29 |

## Critical path

#8 comes first. Each line shows what must merge before an Issue can start.

- #9 needs #8
- #10 needs #8
- #11 needs #9
- #12 needs #8
- #13 needs #12
- #14 needs #9, #12
- #15 needs #8
- #16 needs #9, #11, #14
- #17 needs #10, #11
- #18 needs #8
- #19 needs #9, #10, #18
- #20 needs #11, #17, #18
- #21 needs #12, #13, #14, #18
- #22 needs #15, #18
- #23 needs #17, #18
- #24 needs #15, #16, #18
- #25 needs #19
- #26 needs #20, #21, #25
- #27 needs #22, #23, #24, #26
- #28 needs #27
- #29 needs #27, #28

---

## Dashboard review

When the dashboard is finished, a Pitch Lead (or the Pitch Lead side-quest holder) runs the final review. Each fix
becomes a GitHub Issue labeled `phase-1` through `phase-6`, for the phase it
belongs to, and each review adds one line below.

<Filled in by /dashkit:review-dashboard: one line per review, "- YYYY-MM-DD: fixes in #n, #n".>
