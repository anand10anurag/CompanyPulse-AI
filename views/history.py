from datetime import date

import streamlit as st

from modules.report_history import delete, history
from modules.ui import download, excel, link, title


def show():
    title("Report History", "Local library")
    rows = history()
    if not rows:
        st.info("Saved reports will appear here after your first analysis.")
        link("Upload New File", "Upload Data", "upload_file", "start")
        return
    left, right = st.columns([1.5, 1])
    query = (
        left.text_input("Search by file, category or report ID", placeholder="Search reports")
        .strip()
        .lower()
    )
    dates = right.date_input(
        "Report dates",
        (
            min(date.fromisoformat(row["created"][:10]) for row in rows),
            max(date.today(), max(date.fromisoformat(row["created"][:10]) for row in rows)),
        ),
    )
    found = [
        r
        for r in rows
        if query in (r["name"] + " " + r["category"] + " " + r["id"]).lower()
        and (len(dates) != 2 or dates[0] <= date.fromisoformat(r["created"][:10]) <= dates[1])
    ]
    st.caption(
        f"{len(found)} PDF version(s) found. Dashboards and chat belong to each file. PDF versions are fixed snapshots."
    )
    if len(found) > 6:
        n = st.number_input("Page", 1, (len(found) + 5) // 6, step=1)
        found = found[6 * (n - 1) : 6 * n]
    for r in found:
        rid = r["id"]
        aid = r["analysis_id"]
        with st.container(border=True):
            a, b = st.columns([2, 1])
            a.text(r["name"])
            b.caption(f"{r['kind'].upper()} / {r['status']} / v{r['version']}")
            st.caption(
                f"{r['created'][:19].replace('T', ' ')}   /   {r['category']}   /   Report ID {rid}"
            )
            cols = st.columns(3)
            for col, (label, page, icon) in zip(
                cols,
                [
                    ("View Dashboard", "Business Dashboard", "dashboard"),
                    ("View Insights", "AI Insights", "insights"),
                    ("Continue Chat", "Ask Your Data", "forum"),
                ],
            ):
                with col:
                    link(label, page, icon, rid + page, aid)
            a, b, c = st.columns(3)
            with a:
                download(r, rid)
            with b:
                excel(r, rid)
            with c.popover("Delete Report", icon=":material/delete:"):
                last = len([x for x in rows if x["analysis_id"] == aid]) == 1
                st.warning(
                    "Last version. This removes the upload, cleaned data, metrics and chat too."
                    if last
                    else "Remove only this PDF version? Other versions remain available."
                )
                if st.button("Confirm deletion", key="delete" + rid):
                    delete(rid)
                    if last and st.session_state.get("active") == aid:
                        st.session_state.pop("active", None)
                    st.session_state.flash = "Deleted the selected report."
                    st.rerun()
