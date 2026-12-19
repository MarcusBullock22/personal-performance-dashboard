"""Summary and milestone journal."""

import streamlit as st

from .data import CAL, NOTE, PLAY, SCORE, STUDY, WEIGHT, WORK
from .ui import BLUE, fmt, trend


def journal(days, limit=None):
    notes = days.loc[days[NOTE].ne(""), NOTE].sort_index(ascending=False)
    if limit is None:
        search = st.text_input("Search milestones", placeholder="Search your notes…")
        notes = notes[notes.str.contains(search, case=False, regex=False)]
    if notes.empty:
        st.caption("No matching milestones in this period.")
    for day, note in notes.iloc[:limit].items():
        st.caption(day.strftime("%a  ·  %b %d, %Y"))
        st.text(note)


def overview(days, targets):
    weight = days[WEIGHT].dropna()
    a, b, c, d = st.columns(4)
    a.metric("Latest weight", fmt(weight.iloc[-1] if len(weight) else None, " lb"))
    b.metric("Average calories", fmt(days[CAL].mean(), "", 0))
    c.metric("Study time", fmt(days[STUDY].sum(min_count=1), " h"))
    d.metric("Workouts", fmt(days[WORK].sum(min_count=1), " min", 0))
    left, right = st.columns([1.65, 1])
    with left:
        metric = st.segmented_control(
            "Trend", [WEIGHT, CAL, STUDY, WORK], default=WEIGHT
        )
        metric = metric or WEIGHT
        trend(
            days[metric],
            metric,
            {WEIGHT: "lb", CAL: "kcal", STUDY: "h", WORK: "min"}[metric],
            targets.get(metric),
            BLUE if metric == STUDY else "#087762",
        )
        with st.expander("Daily records"):
            st.dataframe(days.sort_index(ascending=False), width="stretch")
    with right:
        with st.container(border=True):
            st.subheader("Consistency")
            for name, label in [(STUDY, "Study target"), (WORK, "Workout days")]:
                data = days[name].dropna()
                hits = (
                    (data >= targets[name]).sum() if name == STUDY else (data > 0).sum()
                )
                st.progress(
                    float(hits / max(len(data), 1)),
                    text=f"{label}  ·  {hits} of {len(data)} recorded",
                )
            st.caption(
                "Gaming  ·  "
                + fmt(days[PLAY].sum(min_count=1), " h")
                + "     /     Eating score  ·  "
                + fmt(days[SCORE].mean(), " of 5")
            )
        with st.container(border=True):
            st.subheader("Recent milestones")
            journal(days, 3)
