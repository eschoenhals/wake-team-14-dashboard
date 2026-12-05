"""One player's numbers for sample 9, read from the small tables in samples/data/.

The tables are built by samples.build_player_mountain from the NBA platform
database. Nothing here touches that database, so the sample runs on any
machine that has the three files.
"""

from functools import lru_cache
from pathlib import Path

import pandas as pd

DATA = Path(__file__).parent / "data"
ZONES = ["rim", "paint", "mid", "three"]
MIN_SHOTS = 300
DEFAULT_PLAYER = "Stephen Curry"


@lru_cache(maxsize=1)
def _tables() -> dict[str, pd.DataFrame]:
    return {name: pd.read_parquet(DATA / f"{name}.parquet")
            for name in ("player_seasons", "player_hex", "player_arcs")}


def players() -> dict[str, int]:
    """Name -> player id for every player with a 300-shot season, the busiest shooters first."""
    seasons = _tables()["player_seasons"]
    totals = (seasons.groupby(["player_id", "name"])["fga"].sum().reset_index()
              .sort_values(["fga", "name"], ascending=[False, True]))
    out = {}
    for row in totals.itertuples():
        # Two players can share a name; the second one carries his id so both can be chosen.
        name = row.name if row.name not in out else f"{row.name} ({row.player_id})"
        out[name] = int(row.player_id)
    return out


def payload(player_id: int) -> dict:
    """Everything the page needs for one player: each qualifying season's spots, zones and arcs."""
    t = _tables()
    seasons = t["player_seasons"][t["player_seasons"]["player_id"] == player_id].sort_values("season")
    hexes = t["player_hex"][t["player_hex"]["player_id"] == player_id]
    arcs = t["player_arcs"][t["player_arcs"]["player_id"] == player_id]
    out = []
    for s in seasons.itertuples():
        year = int(s.season)
        h = hexes[hexes["season"] == year]
        a = arcs[arcs["season"] == year]
        out.append({
            "season": year, "label": f"{year}-{str(year + 1)[-2:]}", "games": int(s.games), "fga": int(s.fga),
            "zones": {z: {"a": int(getattr(s, f"z{i}a")), "m": int(getattr(s, f"z{i}m")), "p": int(getattr(s, f"z{i}p"))}
                      for i, z in enumerate(ZONES)},
            "hex": h["hex"].tolist(), "a": h["a"].tolist(), "m": h["m"].tolist(), "p": h["p"].tolist(),
            "arcs": [[x / 10, d / 10, int(made), int(spot)]
                     for x, d, made, spot in zip(a["x10"], a["d10"], a["made"], a["hex"])],
        })
    return {"id": int(player_id), "name": str(seasons["name"].iloc[0]), "min_shots": MIN_SHOTS, "seasons": out}
