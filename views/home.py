import streamlit as st

from modules.report_history import history
from modules.ui import go, link


def show():
    rows = history()
    files = list({r["analysis_id"]: r for r in reversed(rows)}.values())[::-1]
    st.markdown(
        """<div class="hero"><div><div class="eyebrow">CompanyPulse AI</div>
    <h1>Business analytics workspace</h1>
    <p>Explore performance, ask questions and save a separate report for every file you analyse.</p></div>
    <svg viewBox="0 0 280 150" aria-hidden="true">
    <g fill="#e8fffa" opacity=".12"><rect x="9" y="83" width="27" height="58" rx="5"/><rect x="53" y="64" width="27" height="77" rx="5"/><rect x="97" y="79" width="27" height="62" rx="5"/><rect x="141" y="39" width="27" height="102" rx="5"/><rect x="185" y="57" width="27" height="84" rx="5"/><rect x="229" y="15" width="27" height="126" rx="5"/></g>
    <path d="M5 114 C50 107 48 72 90 88 S133 40 171 64 S220 59 257 22" fill="none" stroke="#79e2c8" stroke-width="4"/>
    <circle cx="257" cy="22" r="12" fill="#67e6ca" opacity=".25"/><circle cx="257" cy="22" r="5" fill="white"/></svg></div>""",
        unsafe_allow_html=True,
    )
    x, y, z = st.columns(3)
    with x:
        link("Upload New File", "Upload Data", "upload_file", "upload_home", primary=True)
    with y:
        link("View Previous Reports", "Report History", "history", "previous")
    with z:
        if st.button("Try Sample Data", icon=":material/science:", width="stretch"):
            st.session_state.input_mode = "Sample files"
            go("Upload Data")
    x, y, z = st.columns(3)
    x.metric("Total files analysed", len(files))
    y.metric("Total reports generated", len(rows))
    z.metric("Latest analysis", files[0]["uploaded"][:10] if files else "No files yet")
    if not rows:
        st.subheader("Start your first analysis")
        for col, (icon, heading, desc) in zip(
            st.columns(3),
            [
                (
                    "upload_file",
                    "01  Upload data",
                    "Choose a CSV, Excel workbook or text PDF. Check the preview before analysing.",
                ),
                (
                    "insights",
                    "02  Explore the results",
                    "Filter charts, compare departments and check how each KPI was calculated.",
                ),
                (
                    "description",
                    "03  Keep your reports",
                    "Download the PDF and revisit previous versions or conversations anytime.",
                ),
            ],
        ):
            with col.container(border=True):
                st.markdown(f":material/{icon}:")
                st.markdown("**" + heading + "**")
                st.caption(desc)
    else:
        for col, heading, items in zip(
            st.columns(2), ["Recent uploads", "Recent reports"], [files, rows]
        ):
            with col.container(border=True):
                st.subheader(heading)
                for r in items[:4]:
                    st.text(r["name"])
                    if heading == "Recent uploads":
                        st.caption(r["category"] + " / " + r["uploaded"][:16].replace("T", " "))
                        link(
                            "View Dashboard",
                            "Business Dashboard",
                            "analytics",
                            "recent" + r["id"],
                            r["analysis_id"],
                        )
                    else:
                        st.caption(
                            "Version " + str(r["version"]) + " / " + r["created"][:16].replace("T", " ")
                        )
                        link(
                            "Open report history",
                            "Report History",
                            "history",
                            "recentpdf" + r["id"],
                            r["analysis_id"],
                        )
    st.caption("Local storage on this computer. Only send authorised content to Gemini.")
