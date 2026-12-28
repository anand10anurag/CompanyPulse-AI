"""Map actual headings to business meanings without guessing missing metrics."""

import re

import numpy as np
import pandas as pd

from . import financial_analysis, hr_analysis, marketing_analysis, operations_analysis
from .context import EXTRA, extra_columns, metadata, timeline

FIELDS = {
    "Revenue": "sales|total revenue|net sales|sales amount|revenue inr",
    "Expenses": "total expenses|total cost|costs|expense|expense amount",
    "Profit": "total profit|segment profit",
    "Gross profit": "",
    "Operating profit": "",
    "Net profit": "net income",
    "COGS": "cost of goods sold",
    "Delivery": "delivery cost|delivery costs",
    "Payroll": "payroll cost",
    "Advertising": "marketing spend|marketing expenses|ad spend|ad cost|marketing expenditure",
    "Employee ID": "employee number|emp id",
    "Status": "employee status|employment status",
    "Opening": "opening headcount|opening staff",
    "Hires": "new hires|joined",
    "Exits": "departures|leavers",
    "Salary": "annual salary|monthly salary",
    "Satisfaction": "employee satisfaction|satisfaction score",
    "Present days": "days present",
    "Working days": "work days",
    "Applicants": "applications",
    "Conversions": "acquisitions",
    "Clicks": "",
    "Ad revenue": "attributed revenue|campaign revenue",
    "Ad contribution": "incremental gross profit|attributed contribution before ads",
    "Acquisition costs": "customer acquisition spend",
    "New customers": "",
    "Orders": "total orders",
    "Completed": "completed orders",
    "Delivered": "delivered orders",
    "On time": "on time deliveries",
    "Processing hours": "processing time hours",
    "Capacity": "available hours",
    "Used capacity": "used hours",
    "Units": "units produced|units sold",
    "Labor hours": "labour hours",
    "Operating costs": "operational costs",
    "Booked": "tickets booked|bookings",
    "Attended": "check ins|attendance",
    "Customer ID": "client id",
    "Date": "transaction date|order date|sale date",
    "Month": "period",
    "Year": "",
    "Department": "team",
    "City": "branch",
    "Region": "",
    "Category": "cost category",
    "Product": "item",
    "Channel": "marketing channel",
    "Campaign": "campaign name",
    "Segment": "customer segment",
}
DIMENSIONS = "Date Month Year Department City Region Category Product Channel Campaign Segment Status Quarter".split()


def norm(x):
    return re.sub("[^a-z0-9]", "", x.lower())


def detect(df):
    result = {}
    for field, aliases in FIELDS.items():
        options = [norm(x) for x in [field] + aliases.split("|") if x]
        candidates = [c for c in df if norm(c) in options]
        if len(candidates) == 1:
            result[field] = candidates[0]
    result.update(extra_columns(df))
    return result


def periods(df, mapping):
    # Only ISO dates and explicitly ordered year-month keys support time comparisons.
    if "Date" in mapping:
        dates = pd.to_datetime(df[mapping["Date"]], format="%Y-%m-%d", errors="coerce")
    elif "Month" in mapping:
        months = df[mapping["Month"]].astype(str)
        if "Year" in mapping and months.str.fullmatch(r"\d{1,2}").all():
            months = df[mapping["Year"]].astype(str) + "-" + months
        dates = pd.to_datetime(months, format="%Y-%m", errors="coerce")
    else:
        return None
    if dates.isna().any():
        return None
    return dates.dt.strftime("%Y-%m")


class Analysis:
    def __init__(self, df, mapping):
        self.df = df
        self.m = {**({} if "_mapped" in mapping else extra_columns(df)), **mapping}
        self.month, self.labels, self.grain = timeline(df, self.m, periods(df, self.m))
        self.cols = {}
        self.sections = {}
        self.notes = []
        self.series = {}
        self.actions = []
        self.categories = []
        for k, c in mapping.items():
            if k.startswith("_") or k in DIMENSIONS or k in EXTRA or k.endswith(" ID"):
                continue
            if pd.api.types.is_numeric_dtype(df[c]) and np.isfinite(df[c].astype(float)).all():
                self.cols[k] = df[c].astype(float)
            else:
                self.notes.append(f"{k} excluded. Check missing or non-numeric values in {c}.")
        metadata(self)

    def period(self, key):
        return str(self.labels.get(key, key))

    def add(self, section, k, v):
        if v is not None and np.isfinite(v):
            self.sections.setdefault(section, {})[k] = float(v)

    def ratio(self, section, k, a, b, scale=100):
        if b > 0:
            self.add(section, k, a * scale / b)
        else:
            self.notes.append(f"{k} unavailable because the denominator is zero or negative.")

    def sums(self, section, keys):
        for k in keys:
            if k in self.cols:
                self.add(section, k, self.cols[k].sum())

    def run(self):
        for mod in (financial_analysis, hr_analysis, marketing_analysis, operations_analysis):
            mod.calculate(self)
        if self.month is not None and "Customer ID" in self.m:
            cust = self.df[self.m["Customer ID"]]
            dates = sorted(self.month.unique())
            if len(dates) > 1 and not cust.isna().any():
                first = set(cust[self.month == dates[0]])
                last = set(cust[self.month == dates[-1]])
                self.ratio("Sales", "Customer retention %", len(first & last), len(first))
                self.notes.append(
                    f"Retention compares the {self.period(dates[0])} customer cohort with {self.period(dates[-1])}."
                )
        cats = list(self.sections)
        for k, signals in {
            "Sales": ["Customer ID", "Revenue"],
            "Product": ["Product"],
            "HR": ["Department", "Employee ID"],
            "Marketing": ["Campaign", "Channel"],
        }.items():
            if k not in cats and any(x in self.m for x in signals):
                cats.append(k)
        self.categories = cats or ["General"]
        from .decisions import brief

        self.findings = brief(self)
        self.actions = list(dict.fromkeys(self.actions + [x["next"] for x in self.findings]))
        return self

    def metrics(self):
        return {k: v for values in self.sections.values() for k, v in values.items()}


def analyze(df, mapping):
    return Analysis(df, mapping).run()


def fmt(k, v):
    return f"{v:,.2f}".rstrip("0").rstrip(".") + ("%" if k.endswith("%") else "")


def comparisons(a, dimension, measure):
    if measure == "Headcount" and "Employee ID" in a.m:
        return a.df.groupby(dimension, dropna=False)[a.m["Employee ID"]].nunique()
    s = a.cols.get(measure)
    if s is None:
        return pd.Series(dtype=float)
    groups = s.groupby(a.df[dimension].astype("string").fillna("(blank)"))
    return groups.mean() if measure in ("Satisfaction", "Salary", "Processing hours") else groups.sum()
