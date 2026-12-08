"""Animation samples: eleven ideas for making the dashboard move.

Experiments on the `ming-dashboard-samples` branch, not part of the build.
Run from the project folder:

    streamlit run samples/animation_samples.py

Each sample is a small self-contained page (samples/anim/*.html) fed with real
numbers from the team's database (samples/sample_data.py). Every one opens on
its finished frame, which shows the figures in spec.md, and plays on request.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from dashboard import db  # noqa: E402
from samples import player_data  # noqa: E402
from samples import sample_data as sd  # noqa: E402
from samples import team_data  # noqa: E402
from samples.page_builder import page  # noqa: E402

# name: (file, the data it needs, height, what the motion says, where it would go)
SAMPLES = {
    "1. Opening: 37 seasons in five seconds": (
        "tiles.html", ("trends", "referees"), 500,
        "Each headline number runs from its 1985-86 value to today's, so it arrives with its comparison.",
        "Cover page or Overview tiles",
    ),
    "2. Three-pointer: season playback": (
        "three_pointer.html", ("trends",), 560,
        "Time. 100 shots fill up season by season; the run pauses on shortened and COVID seasons.",
        "Three-pointer screen, question 1",
    ),
    "3. Rest: sorting the games": (
        "rest.html", ("rest",), 680,
        "Fair comparison. The games sort themselves road from home, then rested from second night, "
        "which is why the spec compares like with like.",
        "Rest and schedule screen, question 6",
    ),
    "4. Referees: the shuffle": (
        "referees.html", ("referees",), 560,
        "Chance. Deal the same games to referees at random and watch how far luck alone spreads them; "
        "then see the real referees spread further.",
        "Referees screen, questions 9 and 10",
    ),
    "5. Overview: the race": (
        "race.html", ("trends",), 470,
        "Change. Four areas start level in 1985-86; one runs away.",
        "Overview screen, question 11",
    ),
    "6. Playoffs: the switch": (
        "playoffs.html", ("playoffs",), 500,
        "Difference. The same seven bars slide between regular season and playoffs, "
        "so the eye catches what moves and what does not.",
        "Playoffs screen, question 12",
    ),
    "7. Story: the death of the mid-range": (
        "midrange.html", ("zones",), 700,
        "Place. One dot per point a game, standing where it was scored. As the seasons play, "
        "dots leave the middle of the floor for the rim and the arc. A new story, not yet in the spec.",
        "Three-pointer screen, after question 1 (needs the Spec Lead's OK)",
    ),
    "8. Story in 3D: the shot mountain": (
        "shot_mountain.html", ("shots",), 860,
        "Time and place. A column stands on every spot of the floor, as tall as the shots taken there. "
        "As the seasons play, the mid-range hills sink and a ridge rises along the arc, while one game's "
        "worth of real shots flies to the hoop. A new story from a second database, not yet in the spec.",
        "Three-pointer screen, after question 1 (needs the Spec Lead's OK)",
    ),
    "9. Story in 3D: one player's shot mountain": (
        "player_mountain.html", ("grid", "player"), 900,
        "Comparison. Choose a player and the columns stand where that player shoots. Switch to League and they "
        "change into the league's shape; switch to Difference and a column rises where the player shoots more "
        "than the league and a pit sinks into the floor where less. Play runs the player's seasons.",
        "A player screen the spec does not have yet (needs the Spec Lead's OK)",
    ),
    "10. Story in 3D: one team's shot mountain, at both ends": (
        "team_mountain.html", ("shots", "team"), 900,
        "Comparison. Choose a team and the columns stand where it shoots. Switch to Defense and they change into "
        "the shots its opponents took against it. League and Difference work as in sample 9: a column rises where "
        "the share of shots is above the league's and a pit sinks where it is below. Play runs the seasons.",
        "A team screen the spec does not have yet (needs the Spec Lead's OK)",
    ),
    "11. Race: the twenty highest career totals": (
        "stat_race.html", ("race",), 880,
        "Time. Twenty bars grow season by season from 1996-97 and change places as one player passes another: career "
        "points, assists, rebounds or threes. A bar is gray in a season its player did not play.",
        "A player screen the spec does not have yet (needs the Spec Lead's OK)",
    ),
    "12. Race: team titles since 1946-47": (
        "team_race.html", ("team_race",), 960,
        "Time. One bar a franchise grows season by season from 1946-47: championships, conference titles or playoff "
        "appearances. Blue: still playing; gray: folded; +1 in the season it adds one. From the team history table.",
        "A team history screen the spec does not have yet (needs the Spec Lead's OK)",
    ),
    "13. How big a lead is safe": (
        "lead_safety.html", ("lead",), 860,
        "Time. A map of minutes left by size of lead, colored by the share of leaders who went on to win. As the "
        "seasons play, the line of the 90% safe lead moves: it steps up in 2016-17.",
        "A game-flow screen the spec does not have yet (needs the Spec Lead's OK)",
    ),
    "14. The stars' attendance sheet": (
        "star_games.html", ("stars",), 1060,
        "Time. One row for each of the thirty top scorers, one square for each game his team played: played or "
        "missed. As the seasons play, the missed squares spread. Totals turns the rows into bars; pick a name or "
        "click a row to follow one player.",
        "A player availability screen the spec does not have yet (needs the Spec Lead's OK)",
    ),
    "15. The second night of a back-to-back": (
        "back_to_back.html", ("b2b",), 1240,
        "Time. Of every 100 players who played the first night of a back-to-back, how many sat out the second: the "
        "orange dots spread, faster among the top scorers. Beside it, what the second night costs a team in points; "
        "below, the cost by trip, the same player on a second night, and long absences that begin after the game.",
        "A schedule screen the spec does not have yet (needs the Spec Lead's OK)",
    ),
}

# Samples 8 to 11 read small files built from the NBA platform database (python -m samples.build_shot_mountain,
# then samples.build_player_mountain, samples.build_team_mountain and samples.build_stat_race), not the team's database.
SHOT_FILE = Path(__file__).parent / "data" / "shot_mountain.json"
RACE_FILE = Path(__file__).parent / "data" / "stat_race.json"     # sample 11's running totals
# Sample 12 reads data/team_race.json, built by python -m samples.build_team_race from both databases.
TEAM_RACE_FILE = Path(__file__).parent / "data" / "team_race.json"
LEAD_FILE = Path(__file__).parent / "data" / "lead_safety.json"   # sample 13, python -m samples.build_lead_safety
STAR_FILE = Path(__file__).parent / "data" / "star_games.json"    # sample 14, python -m samples.build_star_games
B2B_FILE = Path(__file__).parent / "data" / "back_to_back.json"   # sample 15, python -m samples.build_back_to_back
GRID_FILE = Path(__file__).parent / "data" / "player_grid.json"   # sample 9's larger spots, with the league in them

st.set_page_config(page_title="Animation samples", layout="wide")


@st.cache_data(ttl=600)
def load() -> dict:
    """Every sample's numbers, cached for ten minutes."""
    data = sd.everything(db.get_engine())
    data["shots"] = json.loads(SHOT_FILE.read_text(encoding="utf-8"))
    data["grid"] = json.loads(GRID_FILE.read_text(encoding="utf-8"))
    data["race"] = json.loads(RACE_FILE.read_text(encoding="utf-8"))
    data["team_race"] = json.loads(TEAM_RACE_FILE.read_text(encoding="utf-8"))
    data["lead"] = json.loads(LEAD_FILE.read_text(encoding="utf-8"))
    data["stars"] = json.loads(STAR_FILE.read_text(encoding="utf-8"))
    data["b2b"] = json.loads(B2B_FILE.read_text(encoding="utf-8"))
    return data


@st.cache_data(ttl=600)
def player_names() -> dict:
    """Every player with a season of at least 300 shots, the busiest shooters first."""
    return player_data.players()


@st.cache_data(ttl=600)
def load_player(player_id: int) -> dict:
    """One player's seasons, from the small tables in samples/data/."""
    return player_data.payload(player_id)


@st.cache_data(ttl=600)
def team_names() -> dict:
    """The thirty teams, by today's name."""
    return team_data.teams()


@st.cache_data(ttl=600)
def load_team(team_id: int) -> dict:
    """One team's seasons at both ends of the floor, from the small tables in samples/data/."""
    return team_data.payload(team_id)


st.sidebar.title("Animation samples")
choice = st.sidebar.radio("Sample", list(SAMPLES), label_visibility="collapsed")
st.sidebar.caption(
    "Experiments, not the dashboard. Real numbers from the database; "
    "each sample opens on its finished frame. Press Play."
)

file, needs, height, says, where = SAMPLES[choice]
everything = load()
st.subheader(choice)
st.caption(f"**What the motion says:** {says}  \n**Where it would go:** {where}")
if "player" in needs:
    # The viewer picks from a list; nothing typed here reaches a query.
    names = player_names()
    start = list(names).index(player_data.DEFAULT_PLAYER) if player_data.DEFAULT_PLAYER in names else 0
    who = st.selectbox(f"Player ({len(names)} with a season of at least {player_data.MIN_SHOTS} shots since 2010-11; "
                       "type to search)", list(names), index=start)
    everything = {**everything, "player": load_player(names[who])}
if "team" in needs:
    teams = team_names()
    start = list(teams).index(team_data.DEFAULT_TEAM) if team_data.DEFAULT_TEAM in teams else 0
    which = st.selectbox(f"Team ({len(teams)}, by today's name; every regular season since 2010-11)", list(teams), index=start)
    everything = {**everything, "team": load_team(teams[which])}
# Our own page and our own numbers: nothing a viewer typed ever reaches this frame.
st.iframe(page(file, {key: everything[key] for key in needs}), height=height)
