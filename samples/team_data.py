"""One team's numbers for sample 10, read from the small tables in samples/data/.

The tables are built by samples.build_team_mountain from the NBA platform
database. Nothing here touches that database, so the sample runs on any
machine that has the three files.
"""

from functools import lru_cache
from pathlib import Path

import pandas as pd

DATA = Path(__file__).parent / "data"
ZONES = ["rim", "paint", "mid", "three"]
SIDES = ["off", "def"]             # stored as 0 (the team's own shots) and 1 (its opponents' shots against it)
DEFAULT_TEAM = "Houston Rockets"


@lru_cache(maxsize=1)
def _tables() -> dict[str, pd.DataFrame]:
    return {name: pd.read_parquet(DATA / f"{name}.parquet") for name in ("team_seasons", "team_hex", "team_arcs")}


def teams() -> dict[str, int]:
    """Today's name -> team id, in alphabetical order."""
    seasons = _tables()["team_seasons"]
    return {str(name): int(team_id) for name, team_id in
            seasons.groupby("team")["team_id"].first().sort_index().items()}


def payload(team_id: int) -> dict:
    """Everything the page needs for one team: each season's spots, zones and arcs, at both ends of the floor."""
    t = _tables()
    seasons = t["team_seasons"][t["team_seasons"]["team_id"] == team_id].sort_values(["season", "side"])
    hexes = t["team_hex"][t["team_hex"]["team_id"] == team_id]
    arcs = t["team_arcs"][t["team_arcs"]["team_id"] == team_id]
    out = {}
    for s in seasons.itertuples():
        year, side = int(s.season), int(s.side)
        h = hexes[(hexes["season"] == year) & (hexes["side"] == side)]
        a = arcs[(arcs["season"] == year) & (arcs["side"] == side)]
        season = out.setdefault(year, {"season": year, "label": f"{year}-{str(year + 1)[-2:]}",
                                       "name": str(s.name), "games": int(s.games)})
        season[SIDES[side]] = {
            "fga": int(s.fga),
            "zones": {z: {"a": int(getattr(s, f"z{i}a")), "m": int(getattr(s, f"z{i}m")), "p": int(getattr(s, f"z{i}p"))}
                      for i, z in enumerate(ZONES)},
            "hex": h["hex"].tolist(), "a": h["a"].tolist(), "m": h["m"].tolist(), "p": h["p"].tolist(),
            "arcs": [[x / 10, d / 10, int(made), int(spot)]
                     for x, d, made, spot in zip(a["x10"], a["d10"], a["made"], a["hex"])],
        }
    return {"id": int(team_id), "name": str(seasons["team"].iloc[0]), "seasons": list(out.values())}
