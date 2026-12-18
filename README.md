# Personal performance dashboard

Streamlit pages for exploring workouts, study time, weight, calories and milestones from a Google Sheets CSV export.

## Setup

Use Python 3.11+ in a virtual environment. Run `python -m pip install -r requirements.txt`, copy .env.example to .env and supply your sheet ID and tab GID. Start with `streamlit run app.py`.

Use synthetic data only for a public demo. The CSV endpoint must be readable without a login. Do not make a private health or study log public to use this project. The loader caches responses for 15 minutes. See [utils.py](utils.py) for the date and metric transformations and [pages](pages) for each view.
