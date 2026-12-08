"""The Three-pointer screen (design.md § Three-pointer): questions 1, 2 and 3."""

import pandas as pd
import streamlit as st

from dashboard import charts, db, metrics


@st.cache_data(ttl=600)
def load_share(first_season, last_season):
    return metrics.three_point_share(db.get_engine(), first_season, last_season)


@st.cache_data(ttl=600)
def load_more_threes():
    return metrics.more_threes_win_share(db.get_engine())


@st.cache_data(ttl=600)
def load_better_shooting():
    return metrics.better_shooting_win_share(db.get_engine())


def win_share_tile(label, result):
    """A win share against a coin flip: 50% is what no advantage would look like."""
    return {
        "label": label,
        "value": result["win_share"],
        "kind": "percent",
        "comparison": "vs 50% (coin flip)",
    }


def trend_title(on_file):
    """What the line shows over the chosen seasons: rose, fell, held, or one season."""
    first, last = on_file.iloc[0], on_file.iloc[-1]
    then = charts.fmt(first["three_point_share"], "percent")
    now = charts.fmt(last["three_point_share"], "percent")
    if len(on_file) == 1:
        return f"Three-point share was {now} in {last['season']}"
    if then == now:
        return f"Three-point share was {now} in both {first['season']} and {last['season']}"
    moved = "rose" if last["three_point_share"] > first["three_point_share"] else "fell"
    return f"Three-point share {moved} from {then} to {now}"


share = load_share(1985, 2022)  # all seasons: the takeaway and tiles
more = load_more_threes().iloc[0]
better = load_better_shooting().iloc[0]
first, latest = share.iloc[0], share.iloc[-1]
then = charts.fmt(first["three_point_share"], "percent")
now = charts.fmt(latest["three_point_share"], "percent")
more_wins = charts.fmt(more["win_share"], "percent")
better_wins = charts.fmt(better["win_share"], "percent")

charts.headline(
    f"Threes are now {now} of shots, up from {then}, "
    "and the team that shoots them better wins far more often."
)

charts.kpi_row([
    {
        "label": "Three-point share",
        "value": latest["three_point_share"],
        "kind": "percent",
        "comparison": f"vs {then} in {first['season']}",
    },
    win_share_tile("More-threes win share", more),
    win_share_tile("Better-shooting win share", better),
])

# Question 1: the share season by season. The slider changes this part only.
seasons = share["season"].tolist()
start, end = st.sidebar.select_slider(
    "Season range", options=seasons, value=(seasons[0], seasons[-1])
)
chosen = load_share(int(start[:4]), int(end[:4]))  # "2013-14" starts in 2013
on_file = chosen.dropna(subset=["three_point_share"])

if on_file.empty:
    charts.nothing_to_show(start if start == end else f"{start} to {end}")
else:
    caption = (
        "Threes attempted / all shots, both teams, by season; "
        f"{start} to {end}, regular season"
    )
    # Say so when the title's figures cover fewer seasons than were chosen.
    for season in chosen.loc[chosen["three_point_share"].isna(), "season"]:
        caption += f"; {season} has no games on file"
    charts.headline(trend_title(on_file), caption)
    fig = charts.trend_line(chosen, "season", "three_point_share", kind="percent")
    charts.show(charts.mark_unusual_seasons(fig, chosen, "season", "three_point_share"))

# Questions 2 and 3: how often the team ahead on threes won the game.
charts.headline(
    f"The better three-point shooter wins {better_wins} of games; "
    f"the team taking more threes wins {more_wins}",
    f"{latest['season']} regular season; games tied on the measure are left out "
    f"({charts.fmt(more['games'], 'count')} games for more threes, "
    f"{charts.fmt(better['games'], 'count')} for better shooting)",
)
leaders = pd.DataFrame({
    "team": ["Team shooting threes better", "Team taking more threes"],
    "win_share": [better["win_share"], more["win_share"]],
})
charts.show(charts.ranked_bar(leaders, "team", "win_share", kind="percent"))
