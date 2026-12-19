# Daybook · Personal performance dashboard

Track weight, meals, training, study and milestones in one private Streamlit app. Turso mode supports direct entries and edits. The original read-only Google Sheets workflow remains available until a database is configured. No background polling or scheduled jobs.

## Private database setup

1. Deploy app.py from the repository root. Restrict the app to the intended owner **before** adding settings. Everyone who can open a configured deployment can see, export, edit and delete its data. This is a single-user app.
2. Use a dedicated empty Turso Cloud database with a database-scoped read/write token. Set TURSO_DATABASE_URL and TURSO_AUTH_TOKEN as Streamlit secrets or local environment variables. Never put them in source, screenshots or support requests. Either setting activates database mode. A connection failure stops the app rather than writing elsewhere.
3. On the original restricted deployment, retain both Sheets settings until import completes. Select **Review Google Sheet**. Alternatively upload the original sheet as CSV in a fresh private deployment. Review counts, dates and rows. Import before logging new entries. Blank rows are ignored. Duplicate dates, unreadable numbers, ambiguous headers and invalid dates block migration. Fix a copy first and keep the original unchanged.
4. Select **Import and verify in Turso**. The app checks all normalized fields and records before commit and again afterward. A pre-commit failure rolls back the batch. After an interrupted save refresh before retrying. Never reimport over existing data. Compare dates, totals and notes against the original and download a backup. Retain the original spreadsheet offline. Once verified, remove the two Sheets settings. Regular database reads never request the spreadsheet.
5. For a repository switch, verify the replacement app is restricted before configuring its database. Check the original date range, goals, exports and edit controls there before retiring the old deployment.

## Database workflow

- **Daily check-in** defaults to Eastern time. Choose an existing date to edit it. Use the last row in each session table to add multiple workouts and study sessions. Save the day once. Removal requires a second confirmation.
- **Personal targets** stores goals, workout energy estimate and week start. **Calendar** shows weekly and monthly summaries and target completion over the selected range.
- **Data & backups** generates CSV files in a ZIP or one Excel workbook. Both include all seven tables, including additional spreadsheet fields retained as text and no credentials. Protect these downloads. Formula-like strings are escaped for spreadsheet safety. These are data exports, not automatic disaster recovery.
- A five-minute session snapshot serves navigation, with explicit refresh and invalidation after changes. A revision check rejects concurrent edits. Writes use transactions and bound parameters. The original sheet remains untouched.

## Code map

The persistence layer lives in planner/store.py. The import and backup logic lives in planner/transfer.py. Streamlit forms and session caching live in planner/actions.py. Calendar reporting lives in planner/summary.py. Run python -m unittest discover -v for both database and legacy tests. The SQLite test fixtures require no cloud token.

## Try it locally

Use Python 3.11 or newer in a virtual environment. From the repository root run

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

With no database or Sheets settings present the app labels and displays 42 synthetic days. One missing or invalid setting produces a connection message instead of substituting sample records.

## Optional read-only Sheets mode

Keep the existing GOOGLE_SHEET_ID and GOOGLE_SHEET_GID values. They can come from environment variables, a local .env file or Streamlit secrets. Environment variables take precedence. The sheet ID is the part after /d/ in a Sheets URL. The numeric tab ID follows gid= and can be zero.

```toml
GOOGLE_SHEET_ID = "your-sheet-id"
GOOGLE_SHEET_GID = "0"
```

Never commit these values. The original CSV export must be readable without an interactive Google login. Restrict the app to trusted viewers. They can see the data and the sheet link. App privacy does not change Google's sharing permissions. Do not make a restricted personal sheet public to resolve an export error.

## Sheets-only workflow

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
