"""CompanyPulse AI desktop entry point."""

import os

import streamlit as st
from dotenv import load_dotenv

from modules import database as db
from modules.ui import ROOT, go
from views import (
    chat,
    dashboard,
    financial,
    history,
    home,
    hr,
    insights,
    marketing,
    operations,
    settings,
    upload,
)

load_dotenv(ROOT / ".env")
st.set_page_config(
    page_title="CompanyPulse AI",
    page_icon=":material/analytics:",
    layout="wide",
    initial_sidebar_state="expanded",
)
db.setup()
st.markdown(
    "<style>" + (ROOT / "assets/styles.css").read_text(encoding="utf8") + "</style>",
    unsafe_allow_html=True,
)
pages = {
    "Home": ("home", home),
    "Upload Data": ("upload_file", upload),
    "Business Dashboard": ("dashboard", dashboard),
    "Financial Analytics": ("account_balance_wallet", financial),
    "HR Analytics": ("groups", hr),
    "Marketing Analytics": ("campaign", marketing),
    "Operations Analytics": ("inventory_2", operations),
    "AI Insights": ("auto_awesome", insights),
    "Ask Your Data": ("forum", chat),
    "Report History": ("history", history),
    "Settings": ("settings", settings),
}
page = st.session_state.setdefault("route", "Home")
with st.sidebar:
    st.markdown(
        """<div class="brand"><svg width="35" height="35" viewBox="0 0 36 36"><rect width="36" height="36" fill="#00776E" rx="10"/><path d="M5 19H11L15 10L20 26L24 16H31" stroke="white" stroke-width="2.8" fill="none" stroke-linejoin="round"/></svg><span>CompanyPulse <em>AI</em></span></div>""",
        unsafe_allow_html=True,
    )
    for name, (icon, _) in pages.items():
        label = {
            "Home": "Workspace",
            "Business Dashboard": "Analytics",
            "AI Insights": "Assistant",
            "Report History": "Library",
        }.get(name)
        if label:
            st.caption(label.upper())
        if st.button(
            name,
            icon=f":material/{icon}:",
            width="stretch",
            key="nav" + name,
            type="primary" if page == name else "secondary",
        ):
            go(name)
    
if page != st.session_state.get("rendered"):
    st.session_state.rendered = page
    # Fixed script, with no file content, resets the viewport on navigation.
    st.html(
        """<script>requestAnimationFrame(()=>document.querySelector('[data-testid="stMain"]')?.scrollTo(0,0))</script>""",
        unsafe_allow_javascript=True,
    )
if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))
pages[page][1].show()
