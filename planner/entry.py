"""Prepare an entry locally. Only the user can save it in Sheets."""

from datetime import date

import pandas as pd
import streamlit as st

from .data import CAL, NOTE, PLAY, SCORE, STUDY, WEIGHT, WORK
from .metrics import clipboard_row


@st.dialog("Daily check-in", width="large")
def entry(log, editor):
    st.caption("Fill in what you tracked. Empty fields stay blank.")
    values = {"Date": st.date_input("Log date", date.today(), format="YYYY-MM-DD")}
    if pd.Timestamp(values["Date"]) in log.days.index:
        st.warning("This date already exists. Review the existing row before pasting.")
    with st.form("checkin"):
        columns = st.columns(2)
        for i, name in enumerate([WEIGHT, CAL, WORK, SCORE, STUDY, PLAY]):
            if name in log.headers:
                with columns[i % 2]:
                    if name in (WORK, SCORE, CAL):
                        values[name] = st.number_input(
                            name,
                            1 if name == SCORE else 0,
                            5 if name == SCORE else None,
                            value=None,
                        )
                    else:
                        values[name] = st.number_input(
                            name,
                            min_value=0.1 if name == WEIGHT else 0.0,
                            value=None,
                            step=0.1 if name == WEIGHT else 0.25,
                        )
        if NOTE in log.headers:
            values[NOTE] = st.text_input(NOTE)
        submitted = st.form_submit_button("Prepare row", type="primary")
    if submitted:
        st.caption(
            "Use the copy icon, then paste in column A of a new blank row. "
            "Check any formula columns before saving. Refresh the dashboard afterward."
        )
        st.code(clipboard_row(log.headers, values), language=None)
        if editor:
            st.link_button("Open Google Sheets ↗", editor)
        else:
            st.info("Sample mode. No spreadsheet is connected.")
