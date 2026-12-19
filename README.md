# Daybook · Personal performance dashboard

Use Google Sheets for daily entries and Daybook to review weight, nutrition, study time, training and milestones. The dashboard only reads the selected tab. There are no scheduled jobs, API keys for writing, or background refresh loops.

## Try it locally

Use Python 3.11 or newer in a virtual environment. From the repository root run

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

With neither setting present the app labels and displays 42 synthetic days. One missing or invalid setting produces a connection message instead of substituting sample records.

## Connect the existing tab

Keep the existing GOOGLE_SHEET_ID and GOOGLE_SHEET_GID values. They can come from environment variables, a local .env file or Streamlit secrets. Environment variables take precedence. The sheet ID is the part after /d/ in a Sheets URL. The numeric tab ID follows gid= and can be zero.

```toml
GOOGLE_SHEET_ID = "your-sheet-id"
GOOGLE_SHEET_GID = "0"
```

Never commit these values. The original CSV export must be readable without an interactive Google login. Restrict the app to trusted viewers. They can see the data and the sheet link. App privacy does not change Google's sharing permissions. Do not make a restricted personal sheet public to resolve an export error.

## Daily workflow

1. Select **Daily check-in** and enter only the fields you tracked.
2. Select **Prepare row**, copy the tab-separated line and open **Google Sheets**.
3. Paste into column A on a blank row. Check the date and formula columns before saving. For a date already in the sheet, edit that row in Sheets to avoid duplicates.
4. Select **Refresh data** after Sheets saves. The normal read cache expires after 15 minutes and refresh only clears this tab.

The sheet needs a Date header and at least one supported field. Use one row per day and ISO dates where possible. Supported headers are Weight (lbs), Calories, Workout Minutes, Eating Score (1-5), Study Hours, Gaming Hours and Milestone / Career Note. The copy tool preserves the column order and leaves unrecognized fields blank. It escapes formula-like notes. Nothing is sent to Google until you paste it yourself.

## How the numbers work

- Missing values stay missing. Zero is a recorded value. Duplicate dates use the last nonblank reading per metric and combine notes.
- The seven-day mean and comparisons between consecutive 14-day windows use calendar dates. Averages and completion rates include only recorded values. Streaks end at the last selected log and break on missing days.
- Weight projections fit a line to elapsed days with at least three weigh-ins. They describe a trend, not a clinical prediction. The routine simulator adjusts recent averages separately. A calorie budget is not a measurement of energy expenditure.

## Maintenance

| File | Responsibility |
| --- | --- |
| app.py and planner/dashboard.py | Entry point, navigation, filters and shared targets |
| planner/data.py | LogSource contract, Sheets and sample adapters, daily normalization |
| planner/source.py | Configuration, bounded cache and safe error messages |
| planner/metrics.py | Streaks, calendar comparisons, regression and clipboard formatting |
| planner/entry.py | Daily entry dialog and duplicate-date warning |
| planner/ui.py | Theme, metric formatting, header and shared chart |
| planner/overview.py and planner/details.py | Summary, journal and drill-down views |

Run `python -m unittest -v tests` for offline fixtures, request mocks and Streamlit interaction tests. Add data sources by subclassing LogSource and implementing read. The shared load method applies identical normalization to each source.

The existing restricted Community Cloud deployment uses a small launcher at Python/personal_plan_report/app.py to retain the original URL and secrets. Its adjacent requirements file pins this package to a Git commit. After testing a release, update that pin and verify the private app. A push here alone does not update that deployment.
