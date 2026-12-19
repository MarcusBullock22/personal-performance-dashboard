"""Drill-downs share the daily series but have metric-specific summaries."""

import pandas as pd
import streamlit as st

from .data import CAL, STUDY, WEIGHT, WORK
from .metrics import fortnight, projection, streak
from .ui import BLUE, fmt, trend


def detail(days, metric, targets):
    values = days[metric]
    logged = values.dropna()
    if logged.empty:
        st.info(f"No {metric.lower()} entries in the selected period.")
        return
    if metric == WEIGHT:
        weight_view(days, logged, targets)
        return
    unit = {STUDY: "h", CAL: "kcal", WORK: "min"}[metric]
    a, b, c = st.columns(3)
    a.metric("Daily average", fmt(logged.mean(), " " + unit))
    if metric == CAL:
        b.metric("Target minus intake", fmt(targets[CAL] - logged.mean(), " kcal"))
        c.metric("Recorded days", len(logged))
        st.caption(
            "The target is your intake budget, not an estimate of calories burned."
        )
    else:
        b.metric("Streak at last log", f"{streak(values)} days")
        hit = logged >= targets[STUDY] if metric == STUDY else logged > 0
        c.metric(
            "Target met" if metric == STUDY else "Active days", f"{hit.mean():.0%}"
        )
    change = fortnight(values)
    if change is not None:
        st.caption(
            f"Last 14 days vs previous 14  ·  {change:+.1f} {unit} per recorded day"
        )
    trend(values, metric, unit, targets.get(metric), BLUE)
    if metric == CAL:
        trend(targets[CAL] - values, "Remaining calorie budget", "kcal")


def weight_view(days, logged, targets):
    current, goal = logged.iloc[-1], targets[WEIGHT]
    a, b, c = st.columns(3)
    a.metric("Last weigh-in", fmt(current, " lb"))
    b.metric("Change", f"{current - logged.iloc[0]:+.1f} lb")
    c.metric("Distance to goal", fmt(abs(current - goal), " lb"))
    trend(logged, "Weight history", "lb", goal)
    fit = projection(logged)
    if fit is None:
        st.info("Record weight on three different dates to see the trend.")
        return
    rate, intercept = fit
    st.subheader("If the recorded trend continues")
    a, b, c = st.columns(3)
    a.metric("Daily trend", f"{rate:+.3f} lb")
    for card, horizon in [(b, 30), (c, 90)]:
        estimate = intercept + rate * horizon
        card.metric(f"{horizon} days", fmt(estimate if estimate > 0 else None, " lb"))
    st.caption(
        "Linear extrapolation from logged dates. Short or irregular histories are less reliable."
    )
    if current == goal:
        st.success("Your last weigh-in matches your target.")
    elif rate and 0 < (goal - current) / rate <= 365:
        st.write(
            f"At this rate the goal is about {max(1, round((goal - current) / rate))} days from your last weigh-in."
        )
    with st.expander("What if my routine changes?"):
        recent = days.loc[days.index[-1] - pd.Timedelta(days=13) :]
        calories = st.slider("Daily intake adjustment (kcal)", -500, 500, 0, 50)
        minutes = st.slider("Workout adjustment (min/day)", -30, 60, 0, 5)
        intake, activity = recent[CAL].mean(), recent[WORK].mean()
        st.write("Adjusted daily intake  ·  " + fmt(intake + calories, " kcal", 0))
        if pd.notna(activity):
            adjusted = max(0, activity + minutes)
            st.write("Adjusted workout  ·  " + fmt(adjusted, " min"))
            st.write(
                "Estimated workout energy  ·  "
                + fmt(adjusted * targets["burn"], " kcal", 0)
            )
        st.caption(
            "Uses recorded averages from the last 14 days. These estimates do not change your weight trend."
        )
