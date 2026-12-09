"""Every headline, number tile, and chart on the dashboard, in one house style.

design.md states the style rules in words; this module is where they live in
code. Views call these helpers instead of drawing charts directly, so a view
built by any teammate, in any session, looks like the rest of the dashboard.
To change the look, change the rule in design.md and the matching line here
(and the theme in .streamlit/config.toml), never one view at a time.
In Make it yours the look is the team's to change: change it here and in
design.md in the same commit.

Number kinds: "money" ($1,234, or $5.65 under $10), "count" (1,234),
"percent" (12.3%, from a fraction such as 0.123), "decimal" (12.3) and
"decimal2" (0.90), for measures in points or fouls, and "change" (+931%, -11%),
a change as a whole percent with its sign, from a fraction such as 0.931.
"""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# The accent marks what the headline is about; everything else is neutral.
# Red is kept for a loss or a miss. The accent matches primaryColor in
# .streamlit/config.toml.
ACCENT = "#1F5FA8"
NEUTRAL = "#B4BAC1"
NEGATIVE = "#B23B3B"
TEXT = "#1F2933"

# d3 formats for chart labels, Python formats for headline numbers. Money
# under $10 keeps its cents: a $5.65 average order must not read as $6.
_D3 = {
    "money": "$,.0f", "count": ",.0f", "percent": ".1%", "cents": "$,.2f",
    "decimal": ",.1f", "decimal2": ",.2f", "change": "+.0%",
}
_PY = {
    "money": "${:,.0f}", "count": "{:,.0f}", "percent": "{:.1%}", "cents": "${:,.2f}",
    "decimal": "{:,.1f}", "decimal2": "{:,.2f}", "change": "{:+.0%}",
}

# Seasons a reader should treat with care (design.md, spec.md): marked on every
# season trend that includes them.
UNUSUAL_SEASONS = {
    "1998-99": "Shortened",
    "2011-12": "Shortened",
    "2019-20": "COVID",
    "2020-21": "COVID",
}


def _kind(kind: str, largest: float) -> str:
    return "cents" if kind == "money" and abs(largest) < 10 else kind


def fmt(value, kind: str) -> str:
    """One number written the house way, for headlines and captions."""
    return _PY[_kind(kind, float(value))].format(float(value))


def headline(takeaway: str, note: str = "") -> None:
    """A section's headline: the takeaway as a sentence, then what it measures.

    takeaway: the answer, with its number ("The South earns 35% of sales").
    note: the metric, its period, and its filters, from the spec.
    """
    st.subheader(takeaway)
    if note:
        st.caption(note)


def kpi_row(tiles: list[dict]) -> None:
    """A row of headline numbers, each against a comparison.

    Each tile is {"label", "value", "kind"} plus, optionally, "delta" (the
    change against the comparison, same kind, written to the same precision
    as the value) and "versus" (what it is compared with, such as "vs last
    year"). Instead of "delta", a tile may carry "comparison": a plain note
    written under the value with no arrow or color ("vs 0.47 luck alone"), for
    a figure set beside another rather than changed from it. An optional "unit"
    is written after the value ("points").
    """
    # A long value ("3.8 percentage points") shrinks a little and wraps between words
    # rather than being cut off.
    st.html(
        "<style>[data-testid='stMetricValue'], [data-testid='stMetricValue'] * "
        "{ white-space: normal !important; overflow-wrap: normal !important; word-break: keep-all !important; font-size: clamp(1.4rem, 2.2vw, 2.25rem) !important; }</style>"
    )
    for column, tile in zip(st.columns(len(tiles)), tiles):
        value = fmt(tile["value"], tile["kind"])
        if tile.get("unit"):
            value += f" {tile['unit']}"
        delta = None
        if tile.get("delta") is not None:
            sign = "+" if float(tile["delta"]) >= 0 else "-"
            precision = _kind(tile["kind"], float(tile["value"]))
            delta = sign + _PY[precision].format(abs(float(tile["delta"])))
            if tile.get("versus"):
                delta += f" {tile['versus']}"
        if delta is None and tile.get("comparison"):
            column.metric(
                tile["label"], value, tile["comparison"],
                delta_color="off", delta_arrow="off",
            )
            continue
        column.metric(tile["label"], value, delta)


def ranked_bar(
    df: pd.DataFrame,
    label: str,
    value: str,
    kind: str = "money",
    highlight: str | None = None,
    top: int = 10,
    by_size: bool = False,
) -> go.Figure:
    """Items ranked by size: horizontal bars, largest at the top.

    The highlighted item (the largest, unless named) gets the accent color;
    the rest stay neutral. Each bar carries its value, so the chart needs no
    axis numbers or gridlines. by_size ranks changes by how big they are,
    whichever way they moved.
    """
    data = df.nlargest(top, value)
    focus = highlight if highlight is not None else data.iloc[0][label]
    colors = [ACCENT if item == focus else NEUTRAL for item in data[label]]
    d3 = _D3[_kind(kind, data[value].abs().max())]
    fig = px.bar(data, x=value, y=label, orientation="h")
    fig.update_traces(
        marker_color=colors,
        texttemplate=f"%{{x:{d3}}}",
        textposition="outside",
        cliponaxis=False,
        hovertemplate=f"%{{y}}: %{{x:{d3}}}<extra></extra>",
    )
    fig.update_yaxes(categoryorder="total ascending", title=None)
    if by_size:
        # Plotly draws the first category at the bottom, so list smallest first.
        smallest_first = data.sort_values(value, key=abs)[label].tolist()
        fig.update_yaxes(categoryorder="array", categoryarray=smallest_first)
    fig.update_xaxes(visible=False, rangemode="tozero")
    return _house(fig, height=max(240, 34 * len(data) + 60))


def trend_line(df: pd.DataFrame, date: str, value: str, kind: str = "money") -> go.Figure:
    """Change over time: one line in the accent color, the latest value labeled."""
    data = df.sort_values(date)
    d3 = _D3[_kind(kind, data[value].abs().max())]
    fig = px.line(data, x=date, y=value)
    fig.update_traces(
        line={"color": ACCENT, "width": 3},
        hovertemplate=f"%{{x}}: %{{y:{d3}}}<extra></extra>",
    )
    # A point with no neighbour on either side has no line to draw it, so dot it.
    present = data[value].notna()
    alone = present & ~present.shift(1, fill_value=False) & ~present.shift(-1, fill_value=False)
    if alone.any():
        fig.update_traces(
            mode="lines+markers",
            marker={"color": ACCENT, "size": [8 if dot else 0 for dot in alone]},
        )
    last = data[present].iloc[-1]  # the range may end on a season with no data
    fig.add_annotation(
        x=last[date], y=last[value], text=fmt(last[value], kind),
        showarrow=False, xanchor="left", xshift=8, font={"color": ACCENT, "size": 14},
    )
    fig.update_xaxes(title=None, showgrid=False)
    fig.update_yaxes(title=None, tickformat=d3, gridcolor="#ECEEF1")
    return _house(fig, height=320)


def mark_unusual_seasons(fig: go.Figure, df: pd.DataFrame, season: str, value: str) -> go.Figure:
    """Label the unusual seasons on a season trend, and thin the season labels.

    df holds one row per season (season named like "2022-23"); a season with
    no games on file (2012-13) keeps its row with an empty value, which the
    line shows as a gap. Only the unusual seasons inside df are marked.
    """
    marked = df[df[season].isin(UNUSUAL_SEASONS) & df[value].notna()]
    fig.add_trace(go.Scatter(
        x=marked[season], y=marked[value], mode="markers",
        marker={"color": "white", "size": 10, "line": {"color": TEXT, "width": 2}},
        hovertemplate="%{x}: %{customdata}<extra></extra>",
        customdata=[UNUSUAL_SEASONS[s] for s in marked[season]],
    ))
    for _, row in marked.iterrows():
        fig.add_annotation(
            x=row[season], y=row[value], text=UNUSUAL_SEASONS[row[season]],
            # 2020-21 sits right beside 2019-20, so its label goes under the
            # point to keep the two "COVID" labels from colliding.
            showarrow=False, yshift=-16 if row[season] == "2020-21" else 16,
            font={"color": TEXT, "size": 11}, bgcolor="white",
        )
    fig.update_xaxes(type="category", nticks=10)
    return fig


def show(fig: go.Figure) -> None:
    """Put a chart on the page, full width, without the toolbar."""
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def nothing_to_show(what: str = "these filters") -> None:
    """The note shown when a filter leaves no rows."""
    st.info(f"No data for {what}. Widen the filters to see results.")


def season_range_trend(
    seasons: list[str], load, value: str, *, kind: str, note: str, was, moved,
    slipped=None, floor: float | None = None,
) -> None:
    """A sidebar season range slider and the trend it controls: headline, note and line.

    load(first_year, last_year) returns one row per season; note has {seasons}
    where the chosen range goes. was(figure) and moved(rose, then, now, last_season)
    word the headline for a figure that held and one that changed.
    slipped(season, before), if given, is added to a rise whose last season
    fell from the season before. floor, if given, is where the line's axis starts.
    """
    start, end = st.sidebar.select_slider(
        "Season range", options=seasons, value=(seasons[0], seasons[-1])
    )
    chosen = load(int(start[:4]), int(end[:4]))  # "2013-14" starts in 2013
    on_file = chosen.dropna(subset=[value])
    if on_file.empty:
        nothing_to_show(start if start == end else f"{start} to {end}")
        return

    first, last = on_file.iloc[0], on_file.iloc[-1]
    then, now = fmt(first[value], kind), fmt(last[value], kind)
    if len(on_file) == 1:
        title = f"{was(now)} in {last['season']}"
    elif then == now:
        title = f"{was(now)} in both {first['season']} and {last['season']}"
    else:
        title = moved(last[value] > first[value], then, now, last["season"])
        previous = on_file.iloc[-2]
        before = fmt(previous[value], kind)
        # "The season before" must be the very season before, not one across a gap.
        adjacent = on_file.index[-1] - on_file.index[-2] == 1
        if slipped and adjacent and last[value] > first[value] and last[value] < previous[value] and before != now:
            title += slipped(last["season"], before)

    note = note.format(seasons=f"{start} to {end}")
    # Say so when the title's figures cover fewer seasons than were chosen.
    for season in chosen.loc[chosen[value].isna(), "season"]:
        note += f"; {season} has no games on file"
    headline(title, note)
    fig = trend_line(chosen, "season", value, kind=kind)
    if floor is not None:
        # Headroom above the highest season for its label.
        fig.update_yaxes(range=[floor, float(on_file[value].max()) + 0.03])
    show(mark_unusual_seasons(fig, chosen, "season", value))


def _house(fig: go.Figure, height: int) -> go.Figure:
    fig.update_layout(
        height=height,
        margin={"l": 0, "r": 60, "t": 10, "b": 0},
        plot_bgcolor="white",
        paper_bgcolor="white",
        font={"color": TEXT, "size": 14},
        showlegend=False,
    )
    return fig
