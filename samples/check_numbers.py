"""Print the samples' numbers beside the figures in spec.md.

Run from the project folder:  python -m samples.check_numbers
"""

from dashboard import db
from samples import sample_data as sd


def main() -> None:
    data = sd.everything(db.engine_from_secrets())
    t = {row["season"]: row for row in data["trends"]}
    first, last = t[1985], t[2022]
    today, rest, refs, po = data["today"], data["rest"], data["referees"], data["playoffs"]
    m = refs["measures"]

    def change(key):
        return (last[key] - first[key]) / first[key] * 100

    lines = [
        ("AC-1  three-point share 3.8 -> 38.7", f"{first['three_share']:.1f} -> {last['three_share']:.1f}"),
        ("AC-3  more threes 51.9% of 1,177", f"{today['more_threes']:.1f}% of {today['more_threes_games']:.0f}"),
        ("AC-4  better shooting 70.7% of 1,216", f"{today['better_shooting']:.1f}% of {today['better_shooting_games']:.0f}"),
        ("AC-5  home win share 65.4 -> 58.0", f"{first['home_win']:.1f} -> {last['home_win']:.1f}"),
        ("AC-6  2012-13 missing", str(2012 not in t)),
        ("AC-7  home margin 2.5 over 1,230", f"{today['home_margin']:.1f} over {today['games']:.0f}"),
        ("AC-8  cost road 3.2 (238), home 1.1 (163)",
         f"road {rest['cost']['road']['margin']:.1f} ({rest['cost']['road']['b2b_games']}), "
         f"home {rest['cost']['home']['margin']:.1f} ({rest['cost']['home']['b2b_games']})"),
        ("AC-9  shooting drop 0.9 / 0.3, scoring drop 0.7 / 0.9",
         f"{rest['cost']['road']['shooting']:.1f} / {rest['cost']['home']['shooting']:.1f}, "
         f"{rest['cost']['road']['points']:.1f} / {rest['cost']['home']['points']:.1f}"),
        ("AC-10 back-to-backs 22.2 -> 13.4", f"{first['back_to_backs']:.1f} -> {last['back_to_backs']:.1f}"),
        ("AC-11 fouls 0.90 (0.47), points 1.48 (1.39), 69 referees",
         f"fouls {m['fouls']['gap']:.2f} ({m['fouls']['luck']:.2f}), "
         f"points {m['points']['gap']:.2f} ({m['points']['luck']:.2f}), {refs['referees']} referees, "
         f"{refs['games']} games"),
        ("AC-12 home win share 3.8 (3.5)", f"{m['home_win']['gap']:.1f} ({m['home_win']['luck']:.1f})"),
        ("      shuffled gaps (should sit near luck)",
         f"fouls {m['fouls']['shuffle_gap']:.2f}, points {m['points']['shuffle_gap']:.2f}, "
         f"home win {m['home_win']['shuffle_gap']:.1f}"),
        ("AC-15 +931 / -40 / -21 / -11",
         f"{change('three_share'):+.0f} / {change('back_to_backs'):+.0f} / "
         f"{change('fouls'):+.0f} / {change('home_win'):+.0f}"),
    ]
    spec16 = {"three_share": "33.9 / 36.1", "more_threes": "50.8 / 51.9",
              "better_shooting": "70.7 / 72.7", "home_win": "57.3 / 59.1",
              "home_margin": "2.3 / 3.8", "fouls": "40.3 / 42.4",
              "total_points": "215.0 / 210.7", "games": "11979 / 838"}
    for key, want in spec16.items():
        lines.append((f"AC-16/17 {key} {want}",
                      f"{po['regular'][key]:.1f} / {po['playoffs'][key]:.1f}"))
    lines.append(("AC-17 COVID playoff games 168", f"{po['playoffs']['covid_games']:.0f}"))
    lines.append(("      rest dots", f"{len(rest['dots'])} team games, all-games margin {rest['all_margin']:.2f}"))
    for want, got in lines:
        print(f"{want:<58} | {got}")


if __name__ == "__main__":
    main()
