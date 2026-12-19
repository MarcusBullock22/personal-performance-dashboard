"""Shared visual components for the dashboard and drill-down views."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

GREEN = "#087762"
BLUE = "#5067BF"


def theme():
    st.html("""<style>
    .stMainBlockContainer {max-width:1280px;padding-top:2.8rem}
    [data-testid="stMetric"] {padding:16px;background:var(--secondary-background-color,#edf4f2);border:1px solid #dce6e4;
      border-radius:15px;box-shadow:0 3px 12px #18372906}
    [data-testid="stMetricValue"] {font-weight:650;letter-spacing:-.04em}
    .brand {font:bold 19px system-ui;color:var(--text-color,#103a36);letter-spacing:-.6px;margin:0 0 22px}
    .brand b {color:#087762;margin-right:8px}
    .hero {background:radial-gradient(ellipse at 92% 10%,#186958,transparent 57%),#102D31;
      color:#f5fffc;border-radius:20px;padding:24px 28px;margin:4px 0 6px}
    .hero small {color:#9CEBCC;font:bold 11px system-ui;letter-spacing:2px}
    .hero strong {display:block;font:650 clamp(26px,4vw,40px) system-ui;
      letter-spacing:-1.4px;margin:6px 0}
    .hero span {color:#d2e8e4;font-size:14px}
    </style>""")


def banner(title, days, source):
    first, last = days.index.min(), days.index.max()
    st.html(
        f'<div class="hero"><small>{source} &nbsp; / &nbsp; DAILY LOG</small>'
        f"<strong>{title}</strong><span>{first:%b %d, %Y} – {last:%b %d, %Y}"
        f" &nbsp; · &nbsp; {len(days)} days logged</span></div>"
    )


def fmt(value, suffix="", digits=1):
    return "—" if pd.isna(value) else f"{value:,.{digits}f}{suffix}"


def trend(values, title, unit, target=None, color=GREEN):
    """Only compute the rolling series for the selected view."""
    series = values.dropna()
    if series.empty:
        st.info(f"No {title.lower()} entries in this period.")
        return
    fig = go.Figure()
    fig.add_bar(
        x=series.index, y=series, name="Logged", marker_color=color, opacity=0.32
    )
    fig.add_scatter(
        x=series.index,
        y=series.rolling("7D").mean(),
        name="7-day average",
        mode="lines+markers",
        line={"width": 3, "color": color},
        marker_size=5,
    )
    if target is not None:
        fig.add_hline(
            y=target, line_dash="dot", line_color="#BB7134", annotation_text="Target"
        )
    fig.update_layout(
        height=300,
        hovermode="x unified",
        margin={"l": 4, "r": 8, "t": 12, "b": 4},
        legend={"orientation": "h", "y": -0.18},
        paper_bgcolor="white",
        plot_bgcolor="white",
        font_color="#355455",
        yaxis={"title": unit, "gridcolor": "#E7EFED", "zeroline": False},
        xaxis={"showgrid": False, "tickformat": "%b %d"},
    )
    with st.container(border=True):
        st.subheader(title)
        st.plotly_chart(fig, config={"displayModeBar": False}, theme=None)
