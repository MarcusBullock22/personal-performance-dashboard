"""Calendar views use the selected period, including partial weeks."""

import pandas as pd
import streamlit as st

from .data import CAL, STUDY, WEIGHT, WORK


def reports(days, settings, targets):
    period = (
        st.segmented_control("Period", ["Weekly", "Monthly"], default="Weekly")
        or "Weekly"
    )
    freq = (
        "M"
        if period == "Monthly"
        else ("W-SAT" if settings.get("week_start") == "Sunday" else "W-SUN")
    )
    groups = days.groupby(days.index.to_period(freq))
    report = groups.agg({WEIGHT: "last", CAL: "mean"})
    report.columns = ["Last weight", "Avg calories"]
    report["Days logged"] = groups.size()
    report["Study hours"] = groups[STUDY].sum(min_count=1)
    report["Workout min"] = groups[WORK].sum(min_count=1)
    report.index = report.index.astype(str)
    st.dataframe(report.iloc[::-1].round(2), width="stretch")
    st.subheader("Activity calendar")
    st.caption("● Logged  ·  ✓ Both study and workout targets met  ·  – No log")
    index = pd.date_range(days.index.min(), days.index.max())
    first = 6 if settings.get("week_start") == "Sunday" else 0
    grid = {}
    for d in index:
        offset = (d.weekday() - first) % 7
        week = (d - pd.Timedelta(days=offset)).date().isoformat()
        mark = "–"
        if d in days.index:
            mark = (
                "✓" if all(days.at[d, k] >= targets[k] for k in (WORK, STUDY)) else "●"
            )
        grid.setdefault(week, [""] * 7)[offset] = f"{d.day} {mark}"
    labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    st.dataframe(
        pd.DataFrame.from_dict(
            grid, orient="index", columns=labels[first:] + labels[:first]
        ).iloc[::-1],
        width="stretch",
    )
