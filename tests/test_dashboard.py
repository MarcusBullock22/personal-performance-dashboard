"""Unit and UI tests. All fixtures are synthetic and network access is mocked."""

import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from planner.data import CAL, NOTE, STUDY, WORK, Example, GoogleSheet, normalize
from planner.metrics import clipboard_row, fortnight, projection, streak
from planner.source import cached


class DailyMetrics(unittest.TestCase):
    def test_sheet_cleaning_and_duplicate_days(self):
        log = normalize(
            pd.DataFrame(
                {
                    "Date": ["1/2/2026", "bad", "2026-01-02"],
                    CAL: ["2,050", "", ""],
                    STUDY: [0, 1, 2],
                    NOTE: ["Started", "", "Done"],
                }
            )
        )
        row = log.days.iloc[0]
        self.assertEqual((log.skipped, log.duplicates), (1, 1))
        self.assertEqual((row[CAL], row[STUDY], row[NOTE]), (2050, 2, "Started · Done"))
        self.assertTrue(pd.isna(row[WORK]))

    def test_missing_days_break_streak(self):
        times = pd.to_datetime(["2026-01-01", "2026-01-04", "2026-01-05"])
        self.assertEqual(streak(pd.Series([1, 1, 2], index=times)), 2)
        self.assertEqual(streak(pd.Series([1, 1, 0], index=times)), 0)

    def test_calendar_projection(self):
        weights = pd.Series(
            [200, 199, 197],
            index=pd.to_datetime(["2026-01-01", "2026-01-03", "2026-01-07"]),
        )
        slope, origin = projection(weights)
        self.assertAlmostEqual(slope, -0.5)
        self.assertAlmostEqual(origin, 197)
        self.assertIsNone(projection(weights.iloc[:2]))

    def test_two_week_ranges(self):
        values = pd.Series(
            [1, 2, 4], index=pd.to_datetime(["2026-01-01", "2026-01-14", "2026-01-28"])
        )
        self.assertAlmostEqual(fortnight(values), 2.5)

    def test_empty_and_invalid(self):
        self.assertTrue(normalize(pd.DataFrame(columns=["Date", WORK])).days.empty)
        with self.assertRaises(ValueError):
            normalize(pd.DataFrame({"Login": ["Required"]}))

    def test_clipboard(self):
        row = clipboard_row(
            ["Date", STUDY, "Other", NOTE, WORK],
            {"Date": "2026-05-06", STUDY: 0, NOTE: " =A1\tfoo\nbar"},
        )
        self.assertEqual(row, "2026-05-06\t0\t\t'=A1 foo bar\t")

    @patch("planner.data.requests.get")
    def test_csv_and_cache_isolation(self, get):
        get.return_value = Mock(content=b"Date,Calories\n2026-01-01,2112", headers={})
        cached.clear()
        for gid in ["0", "0", "1"]:
            self.assertEqual(cached("sample", gid).days.iloc[0][CAL], 2112)
        self.assertEqual(get.call_count, 2)
        cached.clear("sample", "0")
        cached("sample", "1")
        cached("sample", "0")
        self.assertEqual(get.call_count, 3)
        self.assertEqual(get.call_args.kwargs["params"]["gid"], "0")

    @patch("planner.data.requests.get")
    def test_login_response(self, get):
        get.return_value = Mock(headers={"Content-Type": "text/html"})
        with self.assertRaises(ValueError):
            GoogleSheet("sample", "0").load()

    def test_invalid_id(self):
        with self.assertRaises(ValueError):
            GoogleSheet("../", "0")

    @patch("planner.source.setting", return_value="")
    def test_views_and_entry(self, setting):
        app = AppTest.from_file(
            str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=20
        ).run()
        for view in app.radio[0].options:
            app.radio[0].set_value(view).run()
            self.assertFalse(app.exception)
        app.button[0].click().run()
        app.text_input[-1].set_value("Finished study block")
        app.button[-1].click().run()
        self.assertFalse(app.exception)
        self.assertIn("Finished study block", app.code[0].value)

    @patch(
        "planner.source.setting",
        side_effect=lambda key: {
            "GOOGLE_SHEET_ID": "example",
            "GOOGLE_SHEET_GID": "0",
        }.get(key, ""),
    )
    @patch("planner.source.cached", return_value=Example().load())
    def test_sheet_mode(self, cache, setting):
        app = AppTest.from_file(
            str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=20
        ).run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        cache.assert_called_once_with("example", "0")
