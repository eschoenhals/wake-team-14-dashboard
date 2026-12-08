"""The dashboard's screens. Run it with:  streamlit run streamlit_app.py

This file is the frame around the six screens: the sidebar and the opening
page. Each screen lives in views/. Keep every query in dashboard/metrics.py
and draw every chart with dashboard/charts.py.

Rule for a public app on a shared login: no box where a viewer can type SQL.
Filters (dropdowns, sliders, dates) pass values to the queries as parameters.
"""

import streamlit as st

from dashboard import db, metrics

st.set_page_config(page_title="League direction", layout="wide")


# Cached for ten minutes: every viewer shares one answer instead of each
# sending the same query to the server.
@st.cache_data(ttl=600)
def load_about():
    return metrics.about(db.get_engine())


# Checks the database connection once; shows the password message if missing.
load_about()

# The screens, in the order design.md lists them. The first one is where
# the app opens (the cover).
SCREENS = [
    st.Page("views/cover.py", title="Cover", default=True),
    st.Page("views/three_pointer.py", title="Three-pointer"),
    st.Page("views/home_court.py", title="Home court"),
    st.Page("views/rest_and_schedule.py", title="Rest and schedule"),
    st.Page("views/referees.py", title="Referees"),
    st.Page("views/playoffs.py", title="Playoffs"),
    st.Page("views/explore.py", title="Explore"),
]

st.navigation(SCREENS).run()
