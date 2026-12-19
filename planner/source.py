"""Read only the selected tab. Never log a sheet URL or raw HTTP error."""

import os

import streamlit as st
from dotenv import load_dotenv
from requests import RequestException

from .data import Example, GoogleSheet

load_dotenv()


def setting(key):
    value = os.getenv(key)
    if not value:
        try:
            value = st.secrets.get(key)
        except FileNotFoundError:
            return ""
    return "" if value is None else str(value).strip()


@st.cache_data(ttl=900, max_entries=8, show_spinner=False)
def cached(sheet_id, gid):
    return GoogleSheet(sheet_id, gid).load()


def connect():
    sheet_id, gid = setting("GOOGLE_SHEET_ID"), setting("GOOGLE_SHEET_GID")
    if not sheet_id and not gid:
        st.sidebar.info("Sample data · no sheet configured")
        return Example().load(), None
    try:
        sheet = GoogleSheet(sheet_id, gid)
        st.sidebar.link_button("Open Google Sheets", sheet.editor, width="stretch")
        if st.sidebar.button("Refresh data", width="stretch"):
            cached.clear(sheet_id, gid)
        with st.spinner("Reading daily log…"):
            return cached(sheet_id, gid), sheet.editor
    except (ValueError, RequestException, UnicodeError):
        st.error(
            "Could not read this tab. Check the two sheet settings, CSV access and the Date header. "
            "Keep personal data private."
        )
        st.stop()
