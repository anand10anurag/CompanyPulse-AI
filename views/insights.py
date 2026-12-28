"""The analysis, decisions and optional model review stay separate."""

from datetime import date, timedelta
from html import escape

import streamlit as st

from modules import database as db
from modules.ai_insights import (
    consent,
    consume,
    credentials,
    evidence,
    failure,
    gemini,
    request_text,
)
from modules.context import amount, metric_name
from modules.data_analyzer import analyze
from modules.decisions import breakdown, profit_key, reconcile, scenario, summary
from modules.report_history import history, update
from modules.ui import download, link, selected, title


def worklist(aid, a):
    tasks = db.tasks(aid)
    if not a.findings:
        st.info("Map business columns to enable suggested tasks.")
        return
    st.subheader("Turn a finding into a task")
    choices = {x["title"]: x for x in a.findings}
    heading = st.selectbox("Finding", list(choices), key="pick" + aid)
    x = choices[heading]
    prev = next((t for t in tasks if t["title"] == heading), {})
    st.write(x["fact"])
    with st.form("work" + aid + heading):
        who, when, status = st.columns(3)
        owner = who.text_input("Owner", value=prev.get("owner", x["owner"]), max_chars=65)
        due = when.date_input(
            "Due date", date.fromisoformat(prev["due"]) if prev else date.today() + timedelta(days=7)
        )
        states = ["Planned", "In progress", "Done"]
        state = status.selectbox("Status", states, index=states.index(prev.get("status", "Planned")))
        note = st.text_area("Action", value=prev.get("note", x["next"]), max_chars=380)
        st.caption("Track " + x["measure"] + ". Saving updates this finding only.")
        if st.form_submit_button("Save action", type="primary"):
            if not due or not owner.strip() or not note.strip():
                st.warning("Enter an owner, due date and action.")
            else:
                db.save_task(aid, heading, owner, due.isoformat(), state, note)
                st.session_state.flash = "Action saved for this file."
                st.rerun()
    if tasks:
        st.subheader("Saved actions")
        for t in tasks:
            with st.container(border=True):
                overdue = t["status"] != "Done" and t["due"] < date.today().isoformat()
                st.caption(
                    ("Overdue   /   " if overdue else "")
                    + t["status"]
                    + "   /   "
                    + t["owner"]
                    + "   /   "
                    + t["due"]
                )
                st.write(t["title"])
                st.text(t["note"])
        st.caption(
            "Your actions and owner names stay in the local workspace. Gemini and reports use the calculated findings only."
        )


def whatif(a, aid):
    st.subheader("What if the margin changed?")
    p = profit_key(a)
    if not p or a.metrics().get("Revenue", 0) <= 0:
        st.info("This scenario requires positive total revenue and a profit measure.")
        return
    g = breakdown(a)
    labels = list(g[g.Revenue > 0].index) if len(g) else []
    focus = st.selectbox(
        "Apply the change to",
        [None] + labels,
        format_func=lambda x: str(x) if x is not None else "All revenue",
        key="focus" + aid,
    )
    points = st.slider("Margin change in percentage points", -5.0, 5.0, 1.0, 0.25, key="shift" + aid)
    diff, total, margin = scenario(a, points, focus)
    cols = st.columns(3)
    cols[0].metric("Change in profit", amount(a, p, diff))
    cols[1].metric("New total " + metric_name(a, p).lower(), amount(a, p, total))
    cols[2].metric("New overall margin", f"{margin:.2f}%")
    base = a.metrics()["Revenue"] if focus is None else g.loc[focus, "Revenue"]
    st.info(
        f"At fixed revenue, {amount(a, 'Revenue', base)} × {points:+.2f} / 100 changes profit by {amount(a, p, diff)}. All other groups remain unchanged."
    )
    st.caption("This is a hypothetical scenario. It leaves your uploaded figures and reports unchanged.")


def compare_total(a, aid):
    st.subheader("Reconcile a reported total")
    st.caption(
        "Compare the full upload with an independently reported figure. Use the same dates, definitions and units. Results are shown to two decimal places."
    )
    options = [
        k
        for k in [
            "Revenue",
            "Profit",
            "Net profit",
            "Operating profit",
            "Gross profit",
            "Expenses",
            "Orders",
            "Hires",
            "Exits",
            "Advertising",
        ]
        if k in a.metrics()
    ]
    if not options:
        st.info("No supported totals are available for this table.")
        return
    key = st.selectbox("Measure", options, format_func=lambda k: metric_name(a, k), key="recon" + aid)
    reported = st.number_input(
        "Published total in the same units",
        value=None,
        key=aid + "published" + key,
        placeholder="Enter a number without commas",
    )
    v = a.metrics()[key]
    st.metric("Calculated from this file", amount(a, key, v))
    if reported is not None:
        diff = reconcile(v, reported)
        if diff == 0:
            st.success("The totals match at this precision.")
        else:
            direction = "below" if diff < 0 else "above"
            st.warning(
                f"The uploaded total is {amount(a, key, abs(diff))} {direction} the published figure."
            )
            st.write(
                "Check the reporting period and profit basis, then compare unrounded figures, missing rows and duplicates. This comparison cannot establish the cause."
            )
    st.caption(
        "Your reference value stays on this screen. It does not change the source, the report or Gemini evidence."
    )


def online(aid, a, obj):
    st.subheader("Gemini review")
    st.caption(
        "Optional. The analysis above runs locally. Cloud responses are drafts that require human review."
    )
    goal = st.selectbox(
        "Focus",
        [
            "Executive summary",
            "Risk review",
            "Growth opportunities",
            "One-month action plan",
            "Interview explanation",
        ],
    )
    language = st.radio("Language", ["English", "Hinglish"], horizontal=True)
    question = f"Write a {goal.lower()} in {language}. Provide two evidence-backed observations, a risk or uncertainty and specific near-term and longer-term actions with owners and KPIs. Cover only supported areas. Use no new figures or invented causes."
    facts = evidence(a, obj)
    ok = consent(request_text(question, facts), "insight" + aid)
    if credentials():
        if st.button("Generate AI Insights", type="primary", disabled=not ok):
            consume()
            with st.spinner("Checking the model draft against the evidence..."):
                try:
                    draft = gemini(question, facts)
                    db.save_insight(aid, "Gemini", goal + "\n" + draft)
                    st.session_state.flash = "Gemini draft saved. Review its evidence before using it."
                except Exception as exc:
                    st.session_state.ai_warning = failure(exc)
                st.rerun()
    if "ai_warning" in st.session_state:
        st.warning(st.session_state.pop("ai_warning"))
    last = db.last_ai(aid)
    if last:
        st.caption("Latest draft. Reference and number checks cannot verify the interpretation.")
        st.text(last["body"])
    with st.expander("Calculated evidence"):
        st.text(facts)
    if last and st.button("Save draft in a new PDF version", icon=":material/note_add:"):
        v = update(aid, include=True)
        st.success(f"Version {v} saved in Report History.")
        download(history(aid)[0], "aipdf")


def show():
    title("AI Insights", "Decision support")
    rec, obj, df = selected()
    aid = rec["id"]
    a = analyze(df, obj["mapping"])
    st.markdown(
        '<div class="brief"><div class="eyebrow">Calculated locally</div>'
        + escape(summary(a, obj))
        + "</div>",
        unsafe_allow_html=True,
    )
    tabs = ["Findings", "Action plan", "What-if", "Check totals", "Gemini"]
    mode = st.radio("Review", tabs, horizontal=True, label_visibility="collapsed", key="view" + aid)
    if mode == "Gemini":
        online(aid, a, obj)
    elif mode == "Check totals":
        compare_total(a, aid)
    elif mode == "Action plan":
        worklist(aid, a)
    elif mode == "What-if":
        whatif(a, aid)
    else:
        if not a.findings:
            if obj.get("text"):
                st.text_area("Extracted text", obj["text"][:4000], height=240, disabled=True)
            else:
                st.info("Review the column mapping to enable KPI comparisons.")
        for idx, x in enumerate(a.findings):
            with st.container(border=True):
                st.caption(f"{idx + 1:02d}   /   {x['area'].upper()}   /   {x['owner']}")
                st.subheader(x["title"])
                st.text(x["fact"])
                st.markdown("**Suggested action**")
                st.text(x["next"])
                st.caption("Track   /   " + x["measure"])
        if a.notes:
            with st.expander("Assumptions and limits"):
                for note in a.notes:
                    st.text(note)
        link("Ask Your Data", "Ask Your Data", "forum", "focuschat")
