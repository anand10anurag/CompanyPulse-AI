"""Interpret source units and time keys once, so PDFs, charts and chat agree."""

import re

import pandas as pd

MONEY = {
    "Revenue",
    "Expenses",
    "Profit",
    "Net profit",
    "Gross profit",
    "Operating profit",
    "COGS",
    "Delivery",
    "Payroll",
    "Advertising",
    "Ad contribution",
    "Ad revenue",
    "Acquisition costs",
    "Operating costs",
    "Average salary",
    "Salary",
    "Cost per acquisition",
    "Customer acquisition cost",
}
EXTRA = {
    "Quarter": ("quarter", "fiscalquarter", "qtr"),
    "Unit": ("unit", "currency", "currencyunit", "moneyunit"),
    "Profit basis": ("profitbasis", "profittype"),
}


def extra_columns(df):
    found = {}
    for key, names in EXTRA.items():
        candidates = [col for col in df if re.sub("[^a-z0-9]", "", str(col).lower()) in names]
        if len(candidates) == 1:
            found[key] = candidates[0]
    return found


def metadata(a):
    a.unit = a.m.get("_unit", "")
    a.basis = "Profit"
    if "Unit" in a.m:
        v = a.df[a.m["Unit"]].astype("string").str.strip()
        if v.isna().any() or v.str.lower().nunique() != 1:
            a.notes.append(
                "Mixed or missing units. Separate the currencies or scales before combining monetary values."
            )
            for k in MONEY:
                a.cols.pop(k, None)
        elif len(str(v.iloc[0])) <= 24:
            a.unit = str(v.iloc[0])
    if not a.unit and "Unit" not in a.m:
        if any(re.search(r"\binr\b|₹", str(x), re.I) for x in a.m.values()):
            a.unit = "INR"
    if "Profit basis" in a.m:
        s = a.df[a.m["Profit basis"]].astype("string").str.strip()
        if s.isna().any() or s.str.lower().nunique() != 1:
            a.notes.append("Profit has inconsistent definitions. Its total has been withheld.")
            a.cols.pop("Profit", None)
        elif len(str(s.iloc[0])) <= 32:
            a.basis = str(s.iloc[0])
    elif str(a.m.get("Profit", "")).lower() == "segment profit":
        a.basis = "Segment profit"
    if a.basis.lower() == "segment profit":
        a.notes.append(
            "Segment profit excludes unallocated items. The totals add the reported rows and may differ from separately rounded annual figures."
        )
    if "Quarter" in a.m and a.month is None:
        a.notes.append(
            "Quarter labels could not be ordered reliably. Use Q1 FY26 or 2026 Q1 and include the year."
        )


def timeline(df, m, dates):
    # Use an orderable key for modelling and display the original fiscal labels.
    if "Quarter" in m and len(df):
        q = df[m["Quarter"]].astype("string").str.strip().str.upper()
        if q.notna().all():
            if dates is not None:
                pairs = pd.DataFrame({"date": dates, "q": q}).drop_duplicates()
                if pairs.date.is_unique and pairs.q.is_unique:
                    return dates, dict(zip(pairs.date, pairs.q)), "Quarter"
            parts = q.str.extract(r"^Q([1-4])[- /]*(?:FY)?\s*(\d{4}|\d{2})$")
            rev = q.str.extract(r"^(?:FY)?\s*(\d{4}|\d{2})[- /]*Q([1-4])$")
            yr = parts[1].fillna(rev[0])
            num = parts[0].fillna(rev[1])
            if yr.notna().all():
                keys = yr.str.replace(r"^(\d\d)$", r"20\1", regex=True) + "-Q" + num
                return keys, dict(zip(keys, q)), "Quarter"
            if q.str.fullmatch("Q[1-4]").all():
                if "Year" in m:
                    keys = df[m["Year"]].astype(str) + "-" + q
                    return keys, {}, "Quarter"
                if dates is None:
                    return q, {}, "Quarter"
        return None, {}, "Quarter"
    if dates is None and "Year" in m and "Month" not in m and "Date" not in m:
        years = df[m["Year"]].astype(str)
        if years.str.fullmatch(r"\d{4}").all():
            return years, {}, "Year"
    if dates is not None:
        d = sorted(dates.unique())
        # A sparse list of month-end snapshots alone cannot prove a quarter.
        if len(d) > 1 and any(
            (pd.Period(y, "M").ordinal - pd.Period(x, "M").ordinal) != 1 for x, y in zip(d, d[1:])
        ):
            return dates, {}, "Period"
        return dates, {}, "Month"
    return dates, {}, "Period"


def metric_name(a, k):
    if k == "Profit":
        return a.basis
    if k == "Margin %" and a.basis.lower() == "segment profit":
        return "Segment margin"
    return k.removesuffix(" %")


def num(v):
    return f"{v:,.2f}".rstrip("0").rstrip(".")


def amount(a, k, v):
    value = num(v)
    if k.endswith("%"):
        return value + "%"
    if k in MONEY and a.unit:
        return value + " " + a.unit
    return value
