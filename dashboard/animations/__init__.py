"""The animated pages added in Make it yours (Issue #29).

Each animation is a small self-contained web page (html/), shown in a frame
with `st.iframe`. It opens on its finished frame, which shows the figures in
spec.md, and plays when the viewer presses Play.

Two kinds of numbers feed them:

- Samples 1 (opening) and 6 (playoffs switch) take their numbers from the
  dashboard's own functions in dashboard/metrics.py, so they match every tile
  and table on the other screens. Nothing that identifies a referee is passed
  on: the opening gets two numbers, the gap and the luck-alone gap.
- Samples 8, 9 and 11 (the Explore screen) read small files built beforehand
  from another database (data/). They are not in spec.md and cannot be
  reconciled to the team's database.
"""

import json
import re
from pathlib import Path

import pandas as pd

from dashboard import charts, metrics

from . import player_data
from .player_data import DEFAULT_PLAYER, MIN_SHOTS  # noqa: F401

HERE = Path(__file__).parent
HTML = HERE / "html"
DATA = HERE / "data"


def page(file: str, data: dict) -> str:
    """One animation as a complete web page: shared style and helpers, its data, its own code.

    A page that starts with a line like `<!-- needs: mountain3d.js -->` also gets that
    helper file from html/, placed after the shared helpers.
    """
    body = (HTML / file).read_text(encoding="utf-8")
    extra = "".join("\n" + (HTML / name).read_text(encoding="utf-8")
                    for name in re.findall(r"<!-- needs: (\S+) -->", body))
    payload = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        f"<style>{(HTML / 'shared.css').read_text(encoding='utf-8')}</style>"
        f"<script>const DATA = {payload};\n{(HTML / 'shared.js').read_text(encoding='utf-8')}{extra}</script>"
        f"</head><body>{body}</body></html>"
    )


def trends(engine) -> list[dict]:
    """One row per season with games: the four measures the opening runs from 1985-86 to today.

    Shares are written in percent (38.7). 2012-13 has no games on file, so it
    has no row. `note` names an unusual season ("COVID season").
    """
    frames = [
        metrics.three_point_share(engine)[["season", "three_point_share"]],
        metrics.home_win_share(engine)[["season", "games", "home_win_share"]],
        metrics.fouls_per_game(engine)[["season", "fouls_per_game"]],
        metrics.back_to_backs_per_team(engine)[["season", "back_to_backs_per_team"]],
    ]
    merged = frames[0]
    for frame in frames[1:]:
        merged = merged.merge(frame, on="season")
    merged = merged.dropna()
    rows = []
    for row in merged.itertuples():
        note = charts.UNUSUAL_SEASONS.get(row.season)
        rows.append({
            "season": int(row.season[:4]), "label": row.season,
            "note": f"{note} season" if note else "",
            "three_share": float(row.three_point_share) * 100,
            "home_win": float(row.home_win_share) * 100,
            "fouls": float(row.fouls_per_game),
            "back_to_backs": float(row.back_to_backs_per_team),
            "games": int(row.games),
        })
    return rows


def referees(engine) -> dict:
    """The fouls gap between referees and the gap luck alone would give, nothing more."""
    gaps = metrics.referee_gaps(engine).set_index("measure").loc["fouls"]
    return {"measures": {"fouls": {"gap": float(gaps["gap"]), "luck": float(gaps["luck_gap"])}}}


def playoffs(engine) -> dict:
    """2013-14 to 2022-23: seven measures, regular season beside playoffs (shares in percent)."""
    table = metrics.playoff_comparison(engine).set_index("season_type")

    def side(season_type: str) -> dict:
        row = table.loc[season_type]
        return {
            "three_share": float(row["three_point_share"]) * 100,
            "more_threes": float(row["more_threes_win_share"]) * 100,
            "better_shooting": float(row["better_shooting_win_share"]) * 100,
            "home_win": float(row["home_win_share"]) * 100,
            "home_margin": float(row["home_margin"]),
            "fouls": float(row["fouls_per_game"]),
            "total_points": float(row["points_per_game"]),
            "games": int(row["games"]),
            "covid_games": int(row["covid_games"]),
        }

    return {"regular": side("Regular Season"), "playoffs": side("Playoffs")}


def _json(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def shot_mountain() -> dict:
    """Sample 8: where the league shoots, season by season."""
    return _json("shot_mountain.json")


def player_grid() -> dict:
    """Sample 9: the floor's spots, with the league in them."""
    return _json("player_grid.json")


def career_race() -> dict:
    """Sample 11: running career totals, season by season."""
    return _json("stat_race.json")


def player_names() -> dict[str, int]:
    """Name -> player id, the busiest shooters first."""
    return player_data.players()


def player(player_id: int) -> dict:
    """One player's seasons for sample 9."""
    return player_data.payload(player_id)
