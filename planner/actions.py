"""Session-local snapshots and explicit, revision-checked database actions."""

import time
from contextlib import closing
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
from requests import RequestException
from turso_serverless import Error as DatabaseError

from . import store
from .data import GoogleSheet
from .source import setting
from .transfer import backup, import_once, prepare


def connection():
    return closing(
        store.remote(setting("TURSO_DATABASE_URL"), setting("TURSO_AUTH_TOKEN"))
    )


def refresh():
    st.session_state.pop("snapshot", None)
    st.session_state.pop("export", None)


def read():
    if st.sidebar.button("Refresh data", width="stretch"):
        refresh()
    saved = st.session_state.get("snapshot")
    if saved and time.monotonic() - saved[0] < 300:
        return saved[1]
    stage = "configuration"
    try:
        with connection() as db:
            stage = "schema"
            if not st.session_state.get("ready"):
                store.initialize(db)
                st.session_state.ready = True
            stage = "snapshot"
            data = store.snapshot(db)
        st.session_state.snapshot = (time.monotonic(), data)
        return data
    except (
        DatabaseError,
        ValueError,
        OSError,
        AssertionError,
        RequestException,
    ) as exc:
        # Never forward a driver message. It may contain credentials or user data.
        if not setting("TURSO_AUTH_TOKEN"):
            detail = "Missing database token"
        elif stage == "configuration":
            detail = "Invalid database address"
        elif any(code in str(exc) for code in ("HTTP status 401", "HTTP status 403")):
            detail = "Database access denied"
        elif "HTTP status 404" in str(exc):
            detail = "Database endpoint unavailable"
        elif "request to" in str(exc):
            detail = "Database unreachable"
        else:
            detail = "Database operation failed"
        st.error(
            f"Could not open Daybook. {detail} ({stage}). Check the private app settings."
        )
        st.stop()


def write(data, action, *args):
    try:
        with connection() as db:
            action(db, store.revision(data), *args)
    except store.Conflict:
        st.warning("Another session changed your log. Refresh before editing again.")
        return
    except (DatabaseError, ValueError, OSError, AssertionError, RequestException):
        st.error(
            "Could not confirm this change. Refresh and verify your entries before retrying."
        )
        return
    refresh()
    st.session_state.pop("pending_import", None)
    st.session_state.notice = "Saved and refreshed."
    st.rerun()


def sessions(data, table, day, columns, unit, maximum):
    """A dynamic table preserves existing sessions and allows adding multiple rows."""
    rows = [r[1:] for r in data[table] if r[0] == day]
    frame = pd.DataFrame(rows, columns=columns)
    frame[unit] = pd.to_numeric(frame[unit]).astype(float)
    config = {k: st.column_config.TextColumn(k) for k in columns if k != unit}
    config[unit] = st.column_config.NumberColumn(
        unit, min_value=0.0, max_value=maximum, required=True
    )
    return st.data_editor(
        frame,
        num_rows="dynamic",
        hide_index=True,
        column_config=config,
        key=f"{table}-{day}",
    )


@st.dialog("Daily check-in", width="large")
def checkin(data):
    day = st.date_input(
        "Date", datetime.now(ZoneInfo("America/New_York")).date()
    ).isoformat()
    old = next((r for r in data["daily_logs"] if r[0] == day), None)
    _, weight, calories, score, gaming = old or (day, None, None, None, None)
    st.caption("Editing this date" if old else "New day · record only what you tracked")
    extra = [
        (field, value)
        for d, field, value in data.get("additional_fields", [])
        if d == day
    ]
    fields = sorted({name for _, name, _ in data.get("additional_fields", [])})
    with st.form(f"day-{day}"):
        a, b = st.columns(2)
        weight = a.number_input("Weight (lb)", min_value=0.1, value=weight, step=0.1)
        calories = b.number_input("Calories", min_value=0.0, value=calories, step=50.0)
        score = a.number_input("Eating score", 1, 5, value=score)
        gaming = b.number_input("Gaming hours", 0.0, 24.0, value=gaming, step=0.25)
        st.write("Workouts")
        work = sessions(
            data,
            "workouts",
            day,
            ["Activity", "Minutes", "Intensity"],
            "Minutes",
            1440.0,
        )
        st.write("Study sessions")
        study = sessions(
            data,
            "study_sessions",
            day,
            ["Subject", "Hours", "Certification"],
            "Hours",
            24.0,
        )
        notes = st.text_area(
            "Milestones · one per line",
            value="\n".join(n for d, n in data["milestones"] if d == day),
        )
        changes = []
        if fields:
            with st.expander("Additional fields"):
                original = dict(extra)
                for i, field in enumerate(fields):
                    value = st.text_area(
                        field,
                        value=original.get(field, ""),
                        key=f"detail-{day}-{i}",
                        height=75,
                    )
                    if value != original.get(field, ""):
                        changes.append((day, field, value))
        save = st.form_submit_button("Save day", type="primary", width="stretch")
    if save:
        record = {
            "daily_logs": [(day, weight, calories, score, gaming)],
            "milestones": [(day, n.strip()) for n in notes.splitlines() if n.strip()],
        }
        for table, frame in [("workouts", work), ("study_sessions", study)]:
            if frame.iloc[:, 1].isna().any():
                st.warning("Enter a duration for every session.")
                return
            record[table] = [
                (day, str(a), float(b), str(c))
                for a, b, c in frame.fillna("").itertuples(index=False, name=None)
            ]
        record["field_changes"] = changes
        if (
            not extra
            and not changes
            and all(v is None for v in (weight, calories, score, gaming))
            and not any(record[k] for k in ("workouts", "study_sessions", "milestones"))
        ):
            st.warning("Add a measurement or session to save.")
            return
        write(data, store.replace_day, day, record)
    if old:
        with st.expander("Remove this day"):
            confirm = st.checkbox(
                f"Delete {day} and all its sessions", key="delete-" + day
            )
            if st.button("Confirm deletion", disabled=not confirm):
                write(data, store.replace_day, day)


def targets(data):
    saved = store.DEFAULTS | dict(data["goals"])
    settings = dict(data["settings"])
    with st.sidebar.expander("Personal targets"), st.form("goals"):
        goals = {
            k: st.number_input(k, min_value=0.01, value=float(v), step=step)
            for (k, v), step in zip(saved.items(), [50.0, 1.0, 0.25, 5.0])
        }
        burn = st.number_input(
            "Workout kcal/min", 0.0, value=float(settings.get("burn", 8))
        )
        start = st.selectbox(
            "Week starts",
            ["Monday", "Sunday"],
            index=int(settings.get("week_start") == "Sunday"),
        )
        if st.form_submit_button("Save preferences"):
            write(data, store.preferences, goals, burn, start)
    return saved | {"burn": float(settings.get("burn", 8))}


def migrate(data):
    st.header("Bring your history into Daybook")
    st.write("Import once into an empty database. The original sheet stays unchanged.")
    sheet_id, gid = setting("GOOGLE_SHEET_ID"), setting("GOOGLE_SHEET_GID")
    if sheet_id and gid:
        review = st.button("Review Google Sheet")
        upload = None
    else:
        upload = st.file_uploader("Daily log CSV", type="csv")
        review = st.button("Review CSV", disabled=upload is None)
    if review:
        st.session_state.pop("pending_import", None)
        try:
            raw = (
                GoogleSheet(sheet_id, gid).read()
                if upload is None
                else pd.read_csv(upload, keep_default_na=False, dtype=str)
            )
            st.session_state.pending_import = prepare(raw)
        except ValueError as exc:
            safe_messages = {
                "Ambiguous column names.",
                "Resolve duplicate or invalid dates before importing.",
                "Some numeric cells could not be read.",
            }
            st.error(
                "Import paused. "
                + (
                    str(exc)
                    if str(exc) in safe_messages
                    else "Check CSV access and headers."
                )
            )
        except (DatabaseError, OSError, AssertionError, RequestException):
            st.error(
                "Import paused. Check access, headers, dates, numbers and duplicate days. No rows were written."
            )
    records = st.session_state.get("pending_import")
    if records:
        days = store.daily(records).days
        st.write(
            f"{len(days)} dates · {days.index.min():%b %d, %Y} to {days.index.max():%b %d, %Y}"
        )
        st.dataframe(days, hide_index=False)
        if records["additional_fields"]:
            extra = pd.DataFrame(
                records["additional_fields"], columns=["Date", "Field", "Value"]
            )
            st.caption(f"Additional cells preserved: {len(extra)}")
            with st.expander("Additional spreadsheet fields"):
                st.dataframe(extra, hide_index=True)
        st.caption(
            "This transfers the displayed personal entries, including health and journal data, to your Turso database."
        )
        if st.button("Import and verify in Turso", type="primary"):
            write(data, import_once, records)


def tools(data):
    if not data["daily_logs"] and "imported" not in dict(data["settings"]):
        migrate(data)
        return
    st.header("Download a private backup")
    st.caption(
        "Includes all dates, sessions, goals and settings. Store these files privately."
    )
    for excel, label, ext in [
        (False, "CSV archive", "zip"),
        (True, "Excel workbook", "xlsx"),
    ]:
        if st.button("Prepare " + label):
            st.session_state.export = (ext, backup(data, excel))
    if "export" in st.session_state:
        ext, content = st.session_state.export
        st.download_button(
            "Download backup", content, "daybook." + ext, on_click="ignore"
        )
