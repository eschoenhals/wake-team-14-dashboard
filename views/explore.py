"""Explore: two animated stories beyond the spec (Make it yours, samples 9 and 11).

These read small files built beforehand from another database, not the
team's. They are not part of the answer to the commissioner's questions;
they show where the game's story could go next. Press Play on each.
"""

import streamlit as st

from dashboard import animations

st.title("Explore")
st.info(
    "Beyond the brief. These two stories use a second database and sit outside "
    "the figures in the spec; the Overview and the area screens carry the answers."
)


# Cached for ten minutes: every viewer shares one answer.
@st.cache_data(ttl=600)
def load_grid():
    return animations.player_grid()


@st.cache_data(ttl=600)
def load_race():
    return animations.career_race()


@st.cache_data(ttl=600)
def load_names():
    return animations.player_names()


@st.cache_data(ttl=600)
def load_player(player_id: int):
    return animations.player(player_id)


st.subheader("One player's shot mountain")
names = load_names()
options = list(names)
start = options.index(animations.DEFAULT_PLAYER) if animations.DEFAULT_PLAYER in options else 0
# The viewer picks from a list; nothing typed reaches a query.
who = st.selectbox(
    f"Player ({len(options)} with a season of at least {animations.MIN_SHOTS} shots since 2010-11; "
    "type to search)",
    options, index=start,
)
st.caption(
    "Choose a player and the columns stand where that player shoots. Switch to League for the "
    "league's shape, or Difference to see where the player shoots more or less than the league."
)
st.iframe(
    animations.page("player_mountain.html", {"grid": load_grid(), "player": load_player(names[who])}),
    height=900,
)

st.subheader("Race: the twenty highest career totals")
st.caption(
    "Twenty bars grow season by season from 1996-97 and change places as one player passes "
    "another: career points, assists, rebounds or threes."
)
st.iframe(animations.page("stat_race.html", {"race": load_race()}), height=880)
