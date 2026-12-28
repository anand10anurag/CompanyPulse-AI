import hashlib

import pandas as pd
import streamlit as st

from modules import database as db
from modules.context import EXTRA
from modules.data_analyzer import FIELDS, detect
from modules.data_cleaner import clean_data, stats
from modules.file_handler import read_file, safe_name, sheets
from modules.report_history import create
from modules.ui import ROOT, go, title


def show():
    title("Upload Data", "New analysis")
    state = st.session_state
    mode = st.radio(
        "Data source",
        ["My file", "Sample files"],
        index=int(state.get("input_mode") == "Sample files"),
        horizontal=True,
    )
    state.input_mode = mode
    if mode == "My file":
        file = st.file_uploader(
            "CSV, XLSX or text PDF • Maximum 15 MB",
            type=["csv", "xlsx", "pdf"],
            key="file" + str(state.get("epoch", 0)),
        )
        if file is None:
            state.pop("pending", None)
            st.caption(
                "Use UTF-8 CSV or an Excel sheet with headers in the first row. Scanned documents need OCR."
            )
            return
        name = file.name
        raw = file.getvalue()
    else:
        samples = ROOT / "data/sample_data"
        name = st.selectbox(
            "Practice dataset",
            sorted(f.name for f in samples.iterdir() if f.suffix in [".csv", ".xlsx", ".pdf"]),
        )
        raw = (samples / name).read_bytes()
        st.caption("Synthetic example. No real company records.")
    try:
        name = safe_name(name)
        sheet = st.selectbox("Excel worksheet", sheets(raw)) if name.lower().endswith(".xlsx") else 0
        digest = (name, hashlib.sha256(raw).hexdigest(), sheet)
        if state.get("pending", {}).get("digest") != digest:
            state.pending = {
                "digest": digest,
                "aid": db.uid(),
                "time": db.now(),
                "read": read_file(name, raw, sheet),
            }
        item = state.pending
        result = item["read"]
        aid = item["aid"]
        kind = name.split(".")[-1].upper()
        st.text(name)
        st.caption(f"{kind}   /   {len(raw) / 1024:,.1f} KB   /   {item['time'][:19].replace('T', ' ')}")
        for msg in result["warnings"]:
            st.warning(msg)
        text = result["text"]
        tables = result["tables"]
        label = next(iter(tables), "Text only")
        if text:
            with st.expander("Preview extracted PDF text", expanded=not tables):
                st.text(text[:3000])
            if tables:
                label = st.selectbox(
                    "Table for KPIs • confirm the detected headers", list(tables) + ["Text only"]
                )
            else:
                st.info("No structured table found. Text search, AI and PDF summary are available.")
        mapping = {}
        df = pd.DataFrame()
        quality = dict(before=stats(df), after=stats(df), notes=[])
        if label in tables:
            rawdf = tables[label]
            left, right = st.columns(2)
            convert = left.checkbox("Recognise numeric values, dates and percentages", value=True)
            drop = right.checkbox("Remove exact duplicate rows", value=False, key="dedup" + aid + label)
            df, quality = clean_data(rawdf, drop, convert)
            st.subheader("Data quality")
            for col, (key, count) in zip(st.columns(4), quality["after"].items()):
                col.metric(key, count, help="Before cleaning: " + str(quality["before"][key]))
            with st.expander("Compare before and after"):
                st.dataframe(
                    pd.DataFrame({"Before": quality["before"], "After": quality["after"]}),
                    width="stretch",
                )
                st.caption(
                    "Whitespace trimmed. Empty rows and columns removed. Missing financial amounts are never filled."
                )
                for note in quality["notes"]:
                    st.caption(note)
            tabs = st.tabs(["Clean preview", "Original"])
            tabs[0].dataframe(df.head(20), hide_index=True, width="stretch")
            tabs[1].dataframe(
                rawdf.head(20)
                .astype(str)
                .set_axis([f"{i + 1}. {x}" for i, x in enumerate(rawdf.columns)], axis=1),
                hide_index=True,
                width="stretch",
            )
            mapping = detect(df)
            with st.expander("Column mapping • review or change meanings", expanded=not mapping):
                st.caption(
                    "Only assign equivalent fields. Expenses should include all costs. Ad contribution means incremental gross profit before ad spend."
                )
                st.text(
                    "Detected: "
                    + (
                        ", ".join(f"{c} → {k}" for k, c in mapping.items())
                        or "No standard headings detected"
                    )
                )
                change = st.multiselect(
                    "Select headings to change or ignore", list(df), key="edit" + aid + label
                )
                for c in change:
                    mapping = {k: v for k, v in mapping.items() if v != c}
                for c in change:
                    dest = st.selectbox(
                        "Meaning of " + c,
                        ["Ignore for KPIs"] + list(FIELDS) + list(EXTRA),
                        key="map" + aid + label + c,
                    )
                    if dest in FIELDS or dest in EXTRA:
                        if dest in mapping:
                            st.warning(f"{dest} already assigned. Select both source headings to remap.")
                            st.stop()
                        mapping[dest] = c
            st.caption(
                "Detected metadata   /   "
                + (
                    "   /   ".join(k + " from " + mapping[k] for k in EXTRA if k in mapping)
                    or "Source units as supplied"
                )
            )
            if "Unit" not in mapping:
                unit = st.selectbox(
                    "Monetary unit",
                    ["As supplied", "INR", "INR crore", "INR lakh", "USD", "USD million", "EUR", "GBP"],
                    key="units" + aid + label,
                )
                if unit != "As supplied":
                    mapping["_unit"] = unit
        mapping["_mapped"] = True
        quality["notes"] += result["warnings"]
        obj = dict(
            mapping=mapping,
            quality=quality,
            source=str(sheet or label),
            text=text,
            uploaded=item["time"],
        )
    except Exception as exc:
        st.error(f"Could not read this file. {str(exc)[:260]}")
        return
    if st.button("Analyse File", type="primary", icon=":material/analytics:"):
        messages = [
            "Reading file",
            "Extracting data",
            "Cleaning data",
            "Identifying dataset type",
            "Calculating KPIs",
            "Generating visualisations",
            "Generating insights",
            "Saving analysis",
            "Writing PDF and Excel",
            "Report saved",
        ]
        bar = st.progress(0, text=messages[0])

        def step(i):
            bar.progress(i / 9, text=messages[i])

        try:
            step(1)
            if label in tables:
                step(2)
                df, quality = clean_data(tables[label], drop, convert)
            step(3)
            created = create(name, raw, df, obj, aid, step)
        except Exception as exc:
            bar.empty()
            st.error("Could not save this analysis. " + str(exc)[:300])
            return
        state.pop("pending", None)
        state.epoch = state.get("epoch", 0) + 1
        state.input_mode = "My file"
        state.flash = "Analysis complete. Your first PDF is saved in Report History."
        go("Business Dashboard", created)
