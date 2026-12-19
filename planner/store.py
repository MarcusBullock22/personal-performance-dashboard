"""Single-user Daybook storage. Every save has an optimistic revision check."""

import re
from contextlib import contextmanager
from datetime import date
from uuid import uuid4

import pandas as pd

from .data import CAL, NOTE, PLAY, SCORE, STUDY, WEIGHT, WORK, normalize

# Only these internal identifiers enter SQL. All user values are bound separately.
TABLES = {
    "daily_logs": "day weight calories score gaming",
    "workouts": "day activity minutes intensity",
    "study_sessions": "day subject hours certification",
    "milestones": "day note",
    "additional_fields": "day field value",
    "goals": "name value",
    "settings": "name value",
}
SCHEMA = (
    """CREATE TABLE IF NOT EXISTS daily_logs (
    day TEXT PRIMARY KEY NOT NULL CHECK(date(day) IS NOT NULL AND date(day)=day),
    weight REAL CHECK(weight>0), calories REAL CHECK(calories>=0),
    score INTEGER CHECK(score BETWEEN 1 AND 5 AND score=CAST(score AS INTEGER)),
    gaming REAL CHECK(gaming BETWEEN 0 AND 24))""",
    """CREATE TABLE IF NOT EXISTS workouts (
    day TEXT NOT NULL REFERENCES daily_logs(day), activity TEXT NOT NULL,
    minutes REAL NOT NULL CHECK(minutes BETWEEN 0 AND 1440), intensity TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS study_sessions (
    day TEXT NOT NULL REFERENCES daily_logs(day), subject TEXT NOT NULL,
    hours REAL NOT NULL CHECK(hours BETWEEN 0 AND 24), certification TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS milestones (
    day TEXT NOT NULL REFERENCES daily_logs(day), note TEXT NOT NULL CHECK(length(trim(note))>0))""",
    """CREATE TABLE IF NOT EXISTS additional_fields (
        day TEXT NOT NULL, field TEXT NOT NULL, value TEXT NOT NULL,
        PRIMARY KEY(day,field))""",
    """CREATE TABLE IF NOT EXISTS goals (name TEXT PRIMARY KEY, value REAL NOT NULL CHECK(value>0))""",
    """CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL)""",
    *(
        f"CREATE INDEX IF NOT EXISTS {t}_day ON {t}(day)"
        for t in ("workouts", "study_sessions", "milestones")
    ),
)
DEFAULTS = {CAL: 2000, WEIGHT: 190.0, STUDY: 1.0, WORK: 30.0}


class Conflict(Exception):
    """Another tab wrote data since the last successful read."""


def remote(url, token):
    import turso_serverless

    if not token or not re.fullmatch(
        r"(?:https|libsql|turso)://[A-Za-z0-9.-]+\.(?:turso\.io|turso\.tech)/?", url
    ):
        raise ValueError("Invalid database configuration")
    return turso_serverless.connect(url, auth_token=token, isolation_level=None)


@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.execute("COMMIT")
    except Exception:
        db.execute("ROLLBACK")
        raise


def initialize(db):
    with transaction(db):
        for sql in SCHEMA:
            db.execute(sql)
        db.execute("INSERT OR IGNORE INTO settings VALUES ('revision','initial')")


def snapshot(db):
    """One consistent read, including details for editing and exports."""
    # Pad unlike result sets to the same width for a single network round trip.
    queries = []
    for name, columns in TABLES.items():
        fields = columns.split()
        queries.append(
            f"SELECT '{name}',"
            + ",".join(fields + ["NULL"] * (5 - len(fields)))
            + f" FROM {name} ORDER BY rowid"
        )
    data = {name: [] for name in TABLES}
    sql = " UNION ALL ".join(f"SELECT * FROM ({q})" for q in queries)
    for name, *row in db.execute(sql).fetchall():
        data[name].append(tuple(row[: len(TABLES[name].split())]))
    return data


def revision(data):
    return dict(data["settings"])["revision"]


def claim(db, expected):
    new = uuid4().hex
    changed = db.execute(
        "UPDATE settings SET value=? WHERE name='revision' AND value=?", (new, expected)
    )
    if changed.rowcount != 1:
        raise Conflict()


def insert(db, table, rows):
    if table not in TABLES:
        raise ValueError("Unknown table")
    cols = TABLES[table].split()
    pattern = "(" + ",".join("?" for _ in cols) + ")"
    for start in range(0, len(rows), 150):
        chunk = rows[start : start + 150]
        sql = f"INSERT INTO {table} ({','.join(cols)}) VALUES " + ",".join(
            [pattern] * len(chunk)
        )
        db.execute(sql, [v for row in chunk for v in row])


def replace_day(db, expected, day, record=None):
    """Replace a day and its children atomically, or remove the day on explicit deletion."""
    if date.fromisoformat(day).isoformat() != day:
        raise ValueError("Invalid day")
    with transaction(db):
        claim(db, expected)
        for table in ("workouts", "study_sessions", "milestones", "daily_logs"):
            db.execute(f"DELETE FROM {table} WHERE day=?", (day,))
        # Unmodeled historical fields survive edits and follow explicit day deletion.
        if record is None:
            db.execute("DELETE FROM additional_fields WHERE day=?", (day,))
        if record is not None:
            if len(record["daily_logs"]) != 1 or any(
                r[0] != day for rows in record.values() for r in rows
            ):
                raise ValueError("Mismatched day")
            if (
                sum(r[2] for r in record["workouts"]) > 1440
                or sum(r[2] for r in record["study_sessions"]) > 24
            ):
                raise ValueError("Invalid duration")
            for table in ("daily_logs", "workouts", "study_sessions", "milestones"):
                insert(db, table, record[table])
            for _, field, value in record.get("field_changes", []):
                if value.strip():
                    db.execute(
                        "INSERT OR REPLACE INTO additional_fields VALUES (?,?,?)",
                        (day, field, value),
                    )
                else:
                    db.execute(
                        "DELETE FROM additional_fields WHERE day=? AND field=?",
                        (day, field),
                    )


def preferences(db, expected, goals, burn, week_start):
    with transaction(db):
        claim(db, expected)
        db.execute("DELETE FROM goals")
        insert(db, "goals", list(goals.items()))
        db.execute(
            "INSERT OR REPLACE INTO settings VALUES ('burn',?),('week_start',?)",
            (str(burn), week_start),
        )


def daily(data):
    """Aggregate each child table independently to prevent join multiplication."""
    days = {
        day: {"Date": day, WEIGHT: w, CAL: c, SCORE: s, PLAY: g}
        for day, w, c, s, g in data["daily_logs"]
    }
    for table, metric in [("workouts", WORK), ("study_sessions", STUDY)]:
        for day, _, amount, _ in data[table]:
            days[day][metric] = days[day].get(metric, 0) + amount
    for day, note in data["milestones"]:
        days[day][NOTE] = (days[day].get(NOTE, "") + "\n" + note).strip()
    return normalize(
        pd.DataFrame(
            list(days.values()),
            columns=["Date", WEIGHT, CAL, SCORE, PLAY, WORK, STUDY, NOTE],
        )
    )
