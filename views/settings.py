import os
import streamlit as st

from modules import database as db
from modules.ui import title


def show():

    title("Settings", "Workspace")

    settings = db.settings()

    st.caption(
        "Manage your AI and report preferences."
    )

    with st.form("prefs", border=False):

        with st.container(border=True):

            st.subheader("AI Preferences")

            if os.getenv("GEMINI_API_KEY"):
                st.caption("🟢 Gemini configured")
            else:
                st.caption("⚪ Local analysis mode")

            with st.expander("Advanced settings"):

                model = st.text_input(
                    "AI Model",
                    value=(
                        settings.get("model")
                        or os.getenv("GEMINI_MODEL")
                        or "gemini-3.5-flash-lite"
                    ),
                )

        with st.container(border=True):

            st.subheader("Report Preferences")

            excerpt = st.toggle(
                "Include source document excerpts",
                value=settings.get(
                    "excerpts", "yes"
                ) == "yes",
            )

            ai = st.toggle(
                "Include AI-generated insights",
                value=settings.get(
                    "include_ai"
                ) == "yes",
            )

            st.caption(
                "Changes apply to newly generated PDF reports."
            )

        if st.form_submit_button(
            "Save Changes",
            type="primary",
        ):

            if not model.strip():
                st.error("Please enter a model name.")

            else:
                db.preferences(
                    {
                        "model": model.strip(),
                        "excerpts": "yes" if excerpt else "no",
                        "include_ai": "yes" if ai else "no",
                    }
                )

                st.success("Settings saved successfully.")

    with st.expander("Privacy & Data Storage"):

        st.write(
            "Reports and uploaded files are stored locally "
            "without encryption. Keep your workspace private."
        )

        st.write(
            "Data is shared with Gemini only after "
            "your approval."
        )