from html import escape

import pandas as pd
import plotly.express as px
import streamlit as st

from .context import MONEY, extra_columns, metric_name
from .data_analyzer import DIMENSIONS, analyze, fmt
from .decisions import breakdown, profit_key

PALETTE = ["#087F74", "#254F81", "#E59B46", "#6983BC", "#914E76", "#72B0AD", "#597887"]


def plot(fig):
    fig.update_layout(
        height=325,
        margin=dict(t=20, l=82, r=30, b=66),
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(color="#163652"),
        legend=dict(orientation="h", y=-0.23),
        colorway=PALETTE,
    )
    fig.update_yaxes(gridcolor="#eef2f5", automargin=True)
    fig.update_xaxes(automargin=True)
    st.plotly_chart(fig, width="stretch", theme=None)


def filters(df, mapping, aid):
    dims = [k for k in DIMENSIONS if k in mapping and k != "Date" and df[mapping[k]].nunique() <= 250]
    date = mapping.get("Date")
    mask = pd.Series(True, index=df.index)
    with st.expander("Filter dashboard", expanded=False):
        st.caption(
            "These filters change charts and KPIs here. Reports, AI and chat use the full saved selection."
        )
        if date:
            dates = pd.to_datetime(df[date], errors="coerce", format="%Y-%m-%d")
            valid = dates.dropna()
            if not valid.empty:
                lo, hi = valid.min().date(), valid.max().date()
                span = st.date_input(
                    "Date range", (lo, hi), min_value=lo, max_value=hi, key="span" + aid
                )
                if len(span) == 2 and span != (lo, hi):
                    mask &= dates.dt.date.between(*span)
                if "Year" not in mapping:
                    y = st.multiselect("Year", sorted(valid.dt.year.unique().tolist()), key="yr" + aid)
                    if y:
                        mask &= dates.dt.year.isin(y)
                if "Month" not in mapping and "Quarter" not in mapping:
                    mo = st.multiselect(
                        "Month", sorted(valid.dt.strftime("%Y-%m").unique()), key="mo" + aid
                    )
                    if mo:
                        mask &= dates.dt.strftime("%Y-%m").isin(mo)
        if not dims and not date:
            st.caption("No date or category filters are available for this file.")
        for i, k in enumerate(dims):
            if i % 3 == 0:
                cols = st.columns(3)
            values = df[mapping[k]].astype("string")
            pick = cols[i % 3].multiselect(k, sorted(values.dropna().unique()), key=aid + k)
            if pick:
                mask &= values.isin(pick)
    return df[mask]


def cards(values, a):
    keys = list(values)
    n = 4 if len(keys) in (4, 8) else 3
    for i in range(0, len(keys), n):
        for col, k in zip(st.columns(n), keys[i : i + n]):
            label = metric_name(a, k)
            if k in MONEY and a.unit:
                label += " (" + a.unit + ")"
            if k.endswith("growth %") and k.split()[0] in a.series:
                ts = a.series[k.split()[0]]
                first, last = a.period(ts.index[0]), a.period(ts.index[-1])
                if a.grain == "Quarter" and first[2:] == last[2:] and first.startswith("Q"):
                    first, last = first[:2], last[:2]
                label = k.split()[0] + " change (" + first + " to " + last + ")"
            col.metric(label, fmt(k, values[k]))


def explore(a, section):
    df = a.df
    groups = [
        c
        for c in df
        if (
            not pd.api.types.is_numeric_dtype(df[c])
            or c in a.m.values()
            and c in [a.m.get(x) for x in DIMENSIONS]
        )
        and df[c].nunique() <= 100
        and not c.lower().endswith("id")
    ]
    choices = list(a.cols)
    if "Employee ID" in a.m:
        choices.insert(0, "Headcount")
    preferred = {
        "HR": ["Headcount", "Hires", "Payroll", "Salary"],
        "Marketing": ["Advertising", "Conversions", "Clicks"],
        "Operations": ["Orders", "Booked", "Units"],
        "Financial": ["Revenue", "Expenses", "Profit"],
    }
    nums = list(df.select_dtypes(include="number"))
    if not choices:
        choices = nums
    if not choices:
        st.dataframe(df.head(50), hide_index=True, width="stretch")
        return
    choices = list(dict.fromkeys([k for k in preferred.get(section, []) if k in choices] + choices))
    priority = {
        "HR": ["Department", "Month"],
        "Marketing": ["Channel", "Campaign", "Segment"],
        "Operations": ["Region", "Product"],
        "Financial": ["Category", "City"],
    }.get(section, ["City", "Department", "Region"])
    groups = list(dict.fromkeys([a.m[k] for k in priority if a.m.get(k) in groups] + groups))
    with st.container(border=True):
        st.subheader("Explore the selection")
        b, c, d = st.columns(3)
        measure = b.selectbox("Measure", choices)
        group = c.selectbox("Group by", groups + ["Row number"])
        style = d.selectbox("Chart", ["Bar", "Line", "Pie", "Donut", "Distribution", "Correlation"])
        if style == "Correlation":
            corr = df[nums[:12]].corr()
            if len(corr) < 2 or len(df) < 2:
                st.info("Use at least two numeric columns and two rows.")
            else:
                plot(
                    px.imshow(
                        corr, zmin=-1, zmax=1, color_continuous_scale=["#ca6259", "#f5f8fb", "#00786d"]
                    )
                )
            return
        if measure == "Headcount":
            if a.month is not None:
                df = df[a.month == a.month.max()]
            df = df.dropna(subset=[a.m["Employee ID"]]).drop_duplicates(a.m["Employee ID"], keep="last")
            s = pd.Series(1, index=df.index)
            st.caption("Unique employees in the latest selected roster.")
        else:
            s = a.cols[measure] if measure in a.cols else df[measure]
        if style == "Distribution":
            plot(px.histogram(x=s, labels={"x": measure}, color_discrete_sequence=PALETTE))
            return
        if group == "Row number":
            g = s.head(60).reset_index(drop=True)
            st.caption("First 60 observations.")
        else:
            groupby = s.groupby(df[group].astype("string").fillna("(blank)"))
            avg = measure in ["Salary", "Satisfaction", "Processing hours"]
            g = groupby.mean() if avg else groupby.sum(min_count=1)
            st.caption(("Average" if avg else "Sum") + " by " + group)
        if style in ("Pie", "Donut"):
            if (
                (g < 0).any()
                or g.sum() <= 0
                or len(g) > 15
                or measure in ["Salary", "Satisfaction", "Processing hours"]
            ):
                st.info("Choose a positive additive metric and up to 15 groups.")
                return
            fig = px.pie(
                names=g.index.astype(str),
                values=g.values,
                hole=0.58 if style == "Donut" else 0,
                color_discrete_sequence=PALETTE,
            )
        else:
            func = px.bar if style == "Bar" else px.line
            fig = func(
                x=g.index.astype(str),
                y=g.values,
                labels={"x": group, "y": measure},
                color_discrete_sequence=PALETTE,
            )
            if style == "Line":
                fig.update_traces(mode="lines+markers")
            fig.update_xaxes(type="category")
        plot(fig)


def display(df, obj, aid, section=None):
    if df.empty:
        st.info("Text-only PDF. Use AI Insights or Ask Your Data for the extracted text.")
        st.text_area("Document preview", obj["text"][:8000], height=320, disabled=True)
        return
    df = filters(
        df,
        obj["mapping"] if "_mapped" in obj["mapping"] else {**extra_columns(df), **obj["mapping"]},
        aid,
    )
    if df.empty:
        st.warning("No matching records. Clear one or more filters.")
        return
    a = analyze(df, obj["mapping"])
    context = a.unit or "Source units"
    st.caption(
        f"{len(df):,} of {obj['quality']['after']['Rows']:,} rows   /   {context}   /   {', '.join(a.categories)}"
    )
    for t in a.notes:
        if "withheld" in t or "Mixed or missing" in t or "excluded" in t:
            st.warning(t)
    values = a.sections.get(section, {}) if section else a.metrics()
    if section is None:
        top = [
            k
            for k in [
                "Revenue",
                "Profit",
                "Margin %",
                "Closing headcount",
                "Attrition %",
                "Attendance %",
            ]
            if k in values
        ]
        top = list(dict.fromkeys(top + list(values)))[:6]
        cards({k: values[k] for k in top}, a)
        if len(values) > len(top):
            with st.expander("All indicators"):
                cards(values, a)
    else:
        cards(values, a)
    if not values:
        guidance = {
            "HR": "Employee ID or Opening, Hires and Exits",
            "Financial": "Revenue and Expenses",
            "Marketing": "Advertising, Clicks and Conversions",
            "Operations": "Orders and Completed, or Booked and Attended",
        }
        st.info(
            "No matching KPIs. Check column mapping on upload. Suggested fields: "
            + guidance.get(section, "Revenue, Expenses, City")
        )
    if section and not values:
        return
    if section in ("Financial", None) and a.series and len(next(iter(a.series.values()))) > 1:
        with st.container(border=True):
            st.subheader(
                {"Month": "Monthly", "Quarter": "Quarterly", "Year": "Annual"}.get(a.grain, "Period")
                + " performance"
            )
            trend = pd.DataFrame(a.series).rename(index=a.period, columns=lambda k: metric_name(a, k))
            trend.index.name = a.grain
            chart = px.line(
                trend,
                markers=True,
                labels={"value": context, "variable": "Metric"},
                color_discrete_sequence=PALETTE,
            )
            chart.update_xaxes(type="category")
            plot(chart)
    if section in ("Financial", None):
        group = breakdown(a)
        if len(group) > 1:
            with st.container(border=True):
                st.subheader(group.index.name + " comparison")
                options = list(group)
                mode = st.radio(
                    "Rank by",
                    options,
                    horizontal=True,
                    format_func=lambda k: metric_name(a, profit_key(a) if k == "Profit" else k),
                    key="rank" + aid + str(section),
                )
                scores = group[mode].dropna().nlargest(12).sort_values()
                if mode == "Latest change":
                    data = a.series["Revenue"]
                    st.caption(
                        "Revenue change from "
                        + a.period(data.index[-2])
                        + " to "
                        + a.period(data.index[-1])
                        + ". Only matched groups are shown."
                    )
                if not scores.empty:
                    units = "%" if mode.endswith("%") else context
                    fig = px.bar(
                        x=scores.values,
                        y=scores.index,
                        orientation="h",
                        labels={"x": units, "y": ""},
                        text=[fmt(mode, x) for x in scores],
                    )
                    fig.update_traces(
                        marker_color=["#bb5844" if v < 0 else "#087F74" for v in scores],
                        textposition="auto",
                    )
                    fig.update_yaxes(type="category", title=None)
                    plot(fig)
                with st.expander("Comparison table"):
                    st.dataframe(
                        group.rename(
                            columns={"Profit": metric_name(a, profit_key(a) or "Profit")}
                        ).round(2),
                        width="stretch",
                    )
    find = [x for x in a.findings if not section or x["area"] == section]
    if find:
        x = next((x for x in find if x["title"] == "Margin gap"), find[0])
        st.markdown(
            '<div class="brief"><div class="eyebrow">'
            + escape(x["title"])
            + "</div>"
            + escape(x["fact"])
            + "</div>",
            unsafe_allow_html=True,
        )
    with st.expander("Build a custom chart", expanded=not a.series):
        explore(a, section)
    if a.notes:
        with st.expander("Calculation notes"):
            for line in a.notes:
                st.write(line)
    with st.expander("Preview and quality checks"):
        st.dataframe(df.head(100), hide_index=True, width="stretch")
        st.dataframe(
            pd.DataFrame({"Before": obj["quality"]["before"], "After": obj["quality"]["after"]})
        )
        st.dataframe(df.isna().sum().rename("Blank cells"))
        for note in obj["quality"]["notes"]:
            st.caption(note)
        if not df.select_dtypes(include="number").empty:
            st.dataframe(df.select_dtypes(include="number").describe().T, width="stretch")
