# Daybook

Daybook combines workouts, nutrition, study sessions and journal entries in a daily log. A Streamlit dashboard summarizes progress against personal targets by week and month.

## Local run

From the repository root in a Python 3.11+ virtual environment:

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Without configuration the app displays 42 synthetic days. A partial database configuration stops loading with a connection message.

## Storage modes

| Mode | Configuration | Behavior |
| --- | --- | --- |
| Turso | `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` | Read/write access to a dedicated SQLite-compatible database |
| Google Sheets | `GOOGLE_SHEET_ID` and `GOOGLE_SHEET_GID` | Read-only CSV source accessible without an interactive Google login |
| Sample | No settings | Fictional data for local exploration |

Database settings can come from Streamlit secrets or environment variables. The app is designed for one user. Anyone with access to a configured database session can view, edit, export and delete records.

## Data flow

- [Storage](planner/store.py) handles persistence. [Forms](planner/actions.py) group edits into a daily save and cache session data.
- [Transfers](planner/transfer.py) validate imports and retain extra spreadsheet fields. CSV archives and Excel exports cover seven tables.
- [Calendar summaries](planner/summary.py) use recorded values for averages. Missing observations remain distinct from zero. The seven-day mean uses calendar dates.

## Code organization

Streamlit starts at `app.py`. The [planner package](planner/) owns the interface, persistence and calculations. The [test suite](tests/) separates dashboard behavior from storage and transfer checks. Run it with `python -m unittest discover`. The browser tests pass with Streamlit 1.68.0. Streamlit 1.52.2 fails to replay segmented controls in two AppTest cases.
