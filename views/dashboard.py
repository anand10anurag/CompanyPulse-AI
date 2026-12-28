import streamlit as st

from modules.dashboard import display
from modules.report_history import history, update
from modules.ui import download, excel, link, selected, title


def show(section=None):
    title("Business Dashboard" if not section else section + " Analytics")
    rec, obj, df = selected()
    aid = rec["id"]
    if not section:
        row = history(aid)[0]
        cols = st.columns(4 if row["excel"] else 3)
        with cols[0]:
            download(row, "current")
        if row["excel"]:
            with cols[1]:
                excel(row, "current")
        with cols[-2]:
            link("AI Insights", "AI Insights", "auto_awesome", "ai")
        with cols[-1]:
            link("Upload Another File", "Upload Data", "upload_file", "another", primary=True)
        with st.expander(f"Report options  /  Latest PDF v{row['version']}"):
            st.caption("Each new version preserves earlier PDFs and uses the full saved selection.")
            if st.button("Generate Updated Report", icon=":material/note_add:"):
                v = update(aid)
                st.session_state.flash = f"Saved version {v}. Earlier versions remain in Report History."
                st.rerun()
    display(df, obj, aid, section)
