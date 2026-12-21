import sqlite3
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

import pandas as pd
from streamlit.testing.v1 import AppTest

from planner import store as db
from planner.data import NOTE, STUDY, WORK, Example
from planner.transfer import backup, import_once, prepare


class Persistence(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.db"
        self.conn = sqlite3.connect(self.path)
        self.addCleanup(self.conn.close)
        db.initialize(self.conn)
        self.raw = Example().read()
        self.records = prepare(self.raw)

    def test_same_values_after_import(self):
        token = import_once(self.conn, "initial", self.records)
        data = db.snapshot(self.conn)
        pd.testing.assert_frame_equal(
            db.daily(data).days,
            Example().load().days,
            check_like=True,
            check_dtype=False,
        )
        with self.assertRaises(ValueError):
            import_once(self.conn, token, self.records)
        self.assertEqual(data, db.snapshot(self.conn))

    def test_extra_edit(self):
        record = prepare(self.raw.tail(1))
        day = record["daily_logs"][0][0]
        record["field_changes"] = [(day, "Notes", "Reviewed")]
        db.replace_day(self.conn, "initial", day, record)
        self.assertEqual(
            db.snapshot(self.conn)["additional_fields"], [(day, "Notes", "Reviewed")]
        )

    def test_lossy_import_rejected(self):
        for bad in (
            pd.concat([self.raw, self.raw]),
            self.raw.assign(Date="invalid"),
            self.raw.assign(Calories="bad"),
        ):
            with self.assertRaises(ValueError):
                prepare(bad)

    def test_extra_fields_survive_edits(self):
        raw = self.raw.tail(1).assign(custom="0042")
        records = prepare(raw)
        day = records["daily_logs"][0][0]
        token = import_once(self.conn, "initial", records)
        db.replace_day(self.conn, token, day, prepare(self.raw.tail(1)))
        saved = db.snapshot(self.conn)
        self.assertEqual(saved["additional_fields"], [(day, "custom", "0042")])
        db.replace_day(self.conn, db.revision(saved), day)
        self.assertEqual(db.snapshot(self.conn)["additional_fields"], [])

    def test_rollback(self):
        self.records["workouts"].append(("2026-01-01", "bad", -1, ""))
        with self.assertRaises(sqlite3.IntegrityError):
            import_once(self.conn, "initial", self.records)
        data = db.snapshot(self.conn)
        self.assertEqual(db.revision(data), "initial")
        self.assertFalse(data["daily_logs"])

    def test_sessions_conflicts_and_delete(self):
        rec = prepare(self.raw.tail(1))
        day = rec["daily_logs"][0][0]
        rec["workouts"] = [(day, "run", 5, "easy"), (day, "walk", 15, "easy")]
        rec["study_sessions"] = [(day, "SQL", 1, ""), (day, "Spark", 2, "")]
        db.replace_day(self.conn, "initial", day, rec)
        saved = db.snapshot(self.conn)
        row = db.daily(saved).days.iloc[0]
        self.assertEqual((row[WORK], row[STUDY]), (20, 3))
        with self.assertRaises(db.Conflict):
            db.replace_day(self.conn, "initial", day)
        rec["study_sessions"] = []
        db.replace_day(self.conn, db.revision(saved), day, rec)
        edited = db.snapshot(self.conn)
        self.assertFalse(edited["study_sessions"])
        db.replace_day(self.conn, db.revision(edited), day)
        self.assertFalse(db.snapshot(self.conn)["workouts"])

    def test_exports_and_settings(self):
        self.raw.loc[0, NOTE] = "=1+1"
        token = import_once(self.conn, "initial", prepare(self.raw))
        db.preferences(self.conn, token, db.DEFAULTS, 8, "Sunday")
        data = db.snapshot(self.conn)
        self.assertEqual(dict(data["goals"]), db.DEFAULTS)
        archive = ZipFile(BytesIO(backup(data)))
        self.assertEqual(len(archive.namelist()), len(db.TABLES))
        self.assertIn(b"'=1+1", archive.read("milestones.csv"))
        with pd.ExcelFile(BytesIO(backup(data, True))) as book:
            self.assertEqual(set(book.sheet_names), set(db.TABLES))

    def test_large_import(self):
        frame = pd.concat([self.raw] * 10, ignore_index=True)
        frame.Date = pd.date_range("2020-01-01", periods=len(frame))
        import_once(self.conn, "initial", prepare(frame))
        self.assertEqual(len(db.snapshot(self.conn)["daily_logs"]), 420)

    def test_db_views(self):
        import_once(self.conn, "initial", self.records)
        with (
            patch("planner.source.setting", return_value="fixture"),
            patch(
                "planner.store.remote",
                side_effect=lambda *_: sqlite3.connect(self.path),
            ) as remote,
        ):
            app = AppTest.from_file(
                str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=20
            ).run()
            for name in app.radio[0].options:
                app.radio[0].set_value(name).run()
                self.assertFalse(app.exception)
                self.assertFalse(app.error)
            self.assertEqual(remote.call_count, 1)
            next(b for b in app.button if b.label == "Daily check-in").click().run()
            self.assertFalse(app.exception)
            next(b for b in app.button if b.label == "Save day").click().run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
