from pathlib import Path

import streamlit as st

from . import database as db
from .report_history import history

ROOT = Path(__file__).resolve().parents[1]


def go(page, aid=None):
    if aid:
        st.session_state.active = aid
    st.session_state.route = page
    st.rerun()


def title(heading, label="Analytics workspace"):
    st.markdown(f'<div class="eyebrow">{label}</div>', unsafe_allow_html=True)
    st.title(heading)


def link(text, page, icon, key, aid=None, primary=False):
    if st.button(
        text,
        key=key,
        icon=":material/" + icon + ":",
        type="primary" if primary else "secondary",
        width="stretch",
    ):
        go(page, aid)


def download(row, key):
    pdf = db.path(row["pdf"])
    label = f"CompanyPulse_{row['id'][:8]}_v{row['version']}"
    if pdf.exists():
        st.download_button(
            "Download PDF",
            pdf.read_bytes(),
            label + ".pdf",
            "application/pdf",
            key=key + "pdf",
            icon=":material/download:",
            width="stretch",
            on_click="ignore",
        )
    else:
        st.warning("PDF missing from disk. Generate an updated version.")


def excel(row, key):
    if row["excel"] and db.path(row["excel"]).exists():
        st.download_button(
            "Cleaned Excel",
            db.path(row["excel"]).read_bytes(),
            "Cleaned_" + row["analysis_id"][:8] + ".xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key=key + "xls",
            icon=":material/table_view:",
            width="stretch",
            on_click="ignore",
        )


def selected():
    aid = st.session_state.get("active")
    if not aid:
        rows = history()
        if rows:
            aid = rows[0]["analysis_id"]
            st.session_state.active = aid
    loaded = db.load(aid) if aid else None
    if not loaded:
        st.info("Choose a file to analyse or open a saved report.")
        link("Upload New File", "Upload Data", "upload_file", "empty")
        link("View Previous Reports", "Report History", "history", "past")
        st.stop()
    rec, obj, df = loaded
    st.caption(
        f"{rec['name']}   /   {obj['source']}   /   {rec['created'][:16].replace('T', ' ')}   /   {aid[:8]}"
    )
    return rec, obj, df
