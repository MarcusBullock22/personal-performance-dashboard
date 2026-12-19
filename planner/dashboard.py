"""Single entry point keeps navigation, filters and targets across views."""

from datetime import datetime
from zoneinfo import ZoneInfo

import streamlit as st

from . import actions, source, store
from .data import CAL, NOTE, NUMBERS, STUDY, WEIGHT, WORK
from .details import detail
from .entry import entry
from .overview import journal, overview
from .source import connect
from .summary import reports
from .ui import banner, theme

VIEWS = {
    "Overview": None,
    "Weight": WEIGHT,
    "Calories": CAL,
    "Study": STUDY,
    "Workouts": WORK,
    "Milestones": None,
}


def main():
    st.set_page_config(
        page_title="Daybook · Personal planner", layout="wide", page_icon="📗"
    )
    theme()
    st.sidebar.html('<div class="brand"><b>◩</b> Daybook</div>')
    online = bool(
        source.setting("TURSO_DATABASE_URL") or source.setting("TURSO_AUTH_TOKEN")
    )
    views = list(VIEWS) + (["Calendar", "Data & backups"] if online else [])
    view = st.sidebar.radio("Workspace", views, label_visibility="collapsed")
    if online:
        data = actions.read()
        if "notice" in st.session_state:
            st.success(st.session_state.pop("notice"))
        if st.sidebar.button("Daily check-in", type="primary", width="stretch"):
            actions.checkin(data)
        targets = actions.targets(data)
        if view == "Data & backups" or not data["daily_logs"]:
            actions.tools(data)
            return
        log = store.daily(data)
        editor = None
    else:
        log, editor = connect()
        if st.sidebar.button("Daily check-in", type="primary", width="stretch"):
            entry(log, editor)
    # Pre-filled calendar rows are preserved in exports but aren't check-ins.
    logged = log.days[list(NUMBERS)].notna().any(axis=1) | log.days[NOTE].ne("")
    if online:
        logged |= log.days.index.strftime("%Y-%m-%d").isin(
            {row[0] for row in data["additional_fields"]}
        )
    history = log.days.loc[logged]
    if history.empty:
        st.info("No dated records yet. Add your first daily check-in and refresh.")
        return
    earliest, latest = history.index.min().date(), history.index.max().date()
    today = datetime.now(ZoneInfo("America/New_York")).date()
    end = min(latest, today) if earliest <= today else latest
    dates = st.sidebar.date_input(
        "Date range",
        (earliest, end),
        min_value=earliest,
        max_value=latest,
        format="YYYY-MM-DD",
    )
    if len(dates) != 2:
        st.info("Choose the end of your date range.")
        return
    if not online:
        with st.sidebar.expander("Personal targets"):
            targets = {
                CAL: st.number_input("Daily calories", 1, value=2000, step=50),
                STUDY: st.number_input("Study hours", 0.25, value=1.0, step=0.25),
                WEIGHT: st.number_input("Goal weight (lb)", 1.0, value=190.0),
                "burn": st.number_input("Workout kcal/min", 0.0, value=8.0, step=0.5),
            }
    days = history.loc[str(dates[0]) : str(dates[1])]
    if days.empty:
        st.info("No entries in this range. Try a wider date range.")
        return
    banner(
        "Your progress" if view == "Overview" else view,
        days,
        "TURSO" if online else ("GOOGLE SHEETS" if editor else "SAMPLE"),
    )
    if log.skipped or log.duplicates:
        st.caption(
            f"{log.skipped} rows without valid dates skipped · {log.duplicates} duplicate dates combined"
        )
    if view == "Overview":
        overview(days, targets)
    elif view == "Calendar":
        reports(days, dict(data["settings"]), targets)
    elif view == "Milestones":
        journal(days)
    else:
        detail(days, VIEWS[view], targets)
