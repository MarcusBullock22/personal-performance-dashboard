"""Fail closed on lossy imports. Export every table, never connection secrets."""

from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

from .data import CAL, NOTE, NUMBERS, PLAY, SCORE, STUDY, WEIGHT, WORK, normalize
from .store import TABLES, claim, daily, insert, revision, snapshot, transaction


def prepare(frame):
    frame = frame.copy()
    frame.columns = frame.columns.str.strip()
    frame = frame.replace(r"^\s*$", None, regex=True).dropna(how="all")
    extra = set(frame) - {"Date", NOTE, *NUMBERS}
    if not frame.columns.is_unique:
        raise ValueError("Ambiguous column names.")
    log = normalize(frame)
    if log.skipped or log.duplicates or log.days.empty:
        raise ValueError("Resolve duplicate or invalid dates before importing.")
    for metric in NUMBERS:
        if (
            metric in frame
            and frame[metric].notna().sum() != log.days[metric].notna().sum()
        ):
            raise ValueError("Some numeric cells could not be read.")
    records = {
        k: [] for k in ("daily_logs", "workouts", "study_sessions", "milestones")
    }
    for stamp, row in log.days.iterrows():
        day = stamp.date().isoformat()
        records["daily_logs"].append(
            (
                day,
                *(
                    None if pd.isna(row[k]) else float(row[k])
                    for k in (WEIGHT, CAL, SCORE, PLAY)
                ),
            )
        )
        for key, table in [(WORK, "workouts"), (STUDY, "study_sessions")]:
            if pd.notna(row[key]):
                records[table].append((day, "", float(row[key]), ""))
        if row[NOTE]:
            records["milestones"].append((day, row[NOTE]))
    dates = pd.to_datetime(frame["Date"], format="mixed", errors="raise")
    records["additional_fields"] = [
        (stamp.date().isoformat(), field, str(value))
        for field in sorted(extra)
        for stamp, value in zip(dates, frame[field], strict=True)
        if pd.notna(value)
    ]
    return records


def import_once(db, expected, records):
    with transaction(db):
        claim(db, expected)
        if (
            db.execute("SELECT COUNT(*) FROM daily_logs").fetchone()[0]
            or db.execute("SELECT 1 FROM settings WHERE name='imported'").fetchone()
        ):
            raise ValueError("Import requires an unused database.")
        for table, rows in records.items():
            insert(db, table, rows)
        insert(db, "settings", [("imported", "verified")])
        verify(records, snapshot(db))
    result = snapshot(db)
    verify(records, result)
    return revision(result)


def verify(records, stored):
    for table, rows in records.items():
        if rows != stored[table]:
            raise ValueError("Row comparison failed")
    pd.testing.assert_frame_equal(
        daily(records).days, daily(stored).days, check_exact=True, check_dtype=False
    )


def safe(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def backup(data, excel=False):
    out = BytesIO()
    with (
        pd.ExcelWriter(out, engine="openpyxl")
        if excel
        else ZipFile(out, "w", ZIP_DEFLATED)
    ) as writer:
        for name, columns in TABLES.items():
            frame = pd.DataFrame(data[name], columns=columns.split()).map(safe)
            if excel:
                frame.to_excel(writer, sheet_name=name, index=False)
            else:
                writer.writestr(name + ".csv", frame.to_csv(index=False))
    return out.getvalue()
