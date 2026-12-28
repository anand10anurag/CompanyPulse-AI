"""Reproducible observations. Each finding pairs a calculation with a proposed check."""

import pandas as pd

from .context import amount, metric_name, num

GROUPS = ("Segment", "Product", "City", "Region", "Department", "Category", "Channel", "Campaign")


def dimension(a, order=GROUPS):
    return next((d for d in order if d in a.m and 1 <= a.df[a.m[d]].nunique() <= 500), None)


def profit_key(a):
    return next(
        (k for k in ("Profit", "Net profit", "Operating profit", "Gross profit") if k in a.cols), None
    )


def breakdown(a, dim=None):
    dim = dim or dimension(a)
    if not dim or "Revenue" not in a.cols:
        return pd.DataFrame()
    keys = a.df[a.m[dim]].astype("string").fillna("(Unassigned)")
    g = a.cols["Revenue"].groupby(keys).sum().rename("Revenue").to_frame()
    g.index.name = dim
    pk = profit_key(a)
    if pk:
        g["Profit"] = a.cols[pk].groupby(keys).sum()
        g["Margin %"] = 100 * g.Profit / g.Revenue.where(g.Revenue > 0)
    if g.Revenue.sum() > 0:
        g["Share %"] = 100 * g.Revenue / g.Revenue.sum()
    if a.month is not None and a.month.nunique() >= 2:
        times = sorted(a.month.unique())

        def end(k):
            return a.cols["Revenue"][a.month == k].groupby(keys).sum()

        g["Latest change"] = end(times[-1]) - end(times[-2])
    return g.sort_values("Revenue", ascending=False, kind="stable")


def change(a, k):
    s = a.series.get(k)
    if s is None or len(s) < 2:
        return ""
    start, end = s.iloc[-2], s.iloc[-1]
    delta = end - start
    pct = f" ({delta / start:+.2%})" if start > 0 else ""
    return f"From {a.period(s.index[-2])} to {a.period(s.index[-1])}, {metric_name(a, k).lower()} changed by {amount(a, k, delta)}{pct}, from {num(start)} to {num(end)}."


def scenario(a, points, group=None):
    # A sensitivity, not a prediction. One point is 0.01 of the chosen revenue.
    if group is None:
        rev = a.metrics()["Revenue"]
    else:
        rev = breakdown(a).loc[group, "Revenue"]
    m = a.metrics()
    if rev <= 0 or m["Revenue"] <= 0:
        raise ValueError("Revenue must be positive.")
    delta = rev * points / 100
    target = m[profit_key(a)] + delta
    return float(delta), float(target), float(100 * target / m["Revenue"])


def brief(a):
    cards = []

    def add(area, heading, fact, action, measure, owner):
        cards.append(
            dict(area=area, title=heading, fact=fact, next=action, measure=measure, owner=owner)
        )

    v = a.metrics()
    dim = dimension(a)
    g = breakdown(a, dim)
    pk = profit_key(a)
    if "Revenue" in a.series and len(a.series["Revenue"]) >= 2:
        fact = change(a, "Revenue")
        if pk and pk in a.series and (a.series["Revenue"].tail(2) > 0).all():
            marg = 100 * a.series[pk].tail(2) / a.series["Revenue"].tail(2)
            fact += (
                f" {metric_name(a, pk)} margin moved from {marg.iloc[0]:.2f}% to {marg.iloc[1]:.2f}%."
            )
        add(
            "Financial",
            "Latest performance",
            fact,
            "Separate price, volume and mix changes before revising the plan. Request a unit sales breakdown.",
            "Revenue change and margin",
            "Finance",
        )
    if len(g) > 1 and "Share %" in g and (g.Revenue >= 0).all():
        lead = g.index[0]
        add(
            "Financial",
            "Revenue mix",
            f"{lead} accounted for {g.iloc[0]['Share %']:.2f}% of revenue ({amount(a, 'Revenue', g.iloc[0].Revenue)}), the largest share.",
            f"Check the renewal pipeline for {lead} and compare it with the other groups before setting growth targets.",
            "Revenue share by " + dim.lower(),
            "Business planning",
        )
    if "Margin %" in g:
        margins = g["Margin %"].dropna()
        if len(margins) > 1 and margins.max() > margins.min():
            low, high = margins.idxmin(), margins.idxmax()
            label = "Margin" if pk == "Profit" else f"{pk} margin"
            add(
                "Financial",
                "Margin gap",
                f"{label} was highest in {high} ({margins.max():.2f}%) and lowest in {low} ({margins.min():.2f}%). The gap was {margins.max() - margins.min():.2f} percentage points.",
                f"Review pricing, work mix and direct costs for {low}. Check whether contracts are comparable to {high} before adopting its practices.",
                "Margin by " + dim.lower(),
                "Finance",
            )
    if "Latest change" in g and len(g) > 1:
        delta = g["Latest change"].dropna()
        if len(delta):
            s = a.series["Revenue"]
            parts = []
            if delta.max() > 0:
                parts.append(
                    f"{delta.idxmax()} added the most revenue ({amount(a, 'Revenue', delta.max())})."
                )
            if delta.min() < 0:
                parts.append(
                    f"{delta.idxmin()} had the largest drop ({amount(a, 'Revenue', abs(delta.min()))})."
                )
            if parts:
                period = f"{a.period(s.index[-2])} to {a.period(s.index[-1])}"
                add(
                    "Financial",
                    "Revenue drivers",
                    f"From {period}, "
                    + " ".join(parts)
                    + (
                        " Only groups present in both periods are compared."
                        if len(delta) < len(g)
                        else ""
                    ),
                    "Check whether order timing, pricing or demand changed in the groups with the largest movements.",
                    "Revenue change by " + dim.lower(),
                    "Business planning",
                )
    if "Expenses" in v and "Revenue" in v and v["Revenue"] > 0:
        add(
            "Financial",
            "Cost exposure",
            f"Expenses used {v['Expenses'] / v['Revenue']:.2%} of revenue. " + change(a, "Expenses"),
            "Compare recurring costs with one-off charges. Review supplier terms for the largest recurring items.",
            "Expenses as a share of revenue",
            "Finance",
        )
    if pk and v.get(pk, 0) < 0:
        add(
            "Financial",
            "Loss in this selection",
            f"{metric_name(a, pk)} was {amount(a, pk, v[pk])}.",
            "Separate loss-making transactions from profitable ones and check cost allocations before changing prices.",
            "Loss by period",
            "Finance",
        )
    if "Net hires" in v:
        fact = f"{num(v['Hires'])} hires and {num(v['Exits'])} exits resulted in {num(v['Net hires'])} net hires."
        if "Closing headcount" in v:
            fact += f" Closing headcount was {num(v['Closing headcount'])}."
        if "Department" in a.m:
            exits = a.cols["Exits"].groupby(a.df[a.m["Department"]]).sum()
            if len(exits) and exits.max() > 0:
                fact += f" {exits.idxmax()} recorded {num(exits.max())} exits, the highest count."
        add(
            "HR",
            "Staffing changes",
            fact,
            "Check departure reasons by team and normalise exits by team size before prioritising hiring.",
            "Exits and headcount by team",
            "People operations",
        )
    if "Employee retention %" in v or "Active employees" in v or "Staff attendance %" in v:
        fact = (
            ". ".join(
                f"{k.removesuffix(' %')} was {amount(a, k, v[k])}"
                for k in ("Active employees", "Employee retention %", "Staff attendance %")
                if k in v
            )
            + "."
        )
        add(
            "HR",
            "Workforce coverage",
            fact,
            "Compare team schedules with available staff and verify roster status before planning coverage.",
            "Staffing and attendance",
            "People operations",
        )
    if "ROAS (x)" in v or "Conversion %" in v or "Marketing ROI %" in v:
        fact = " ".join(
            f"{k.removesuffix(' %')} was {amount(a, k, v[k])}."
            for k in ("Conversion %", "ROAS (x)", "Marketing ROI %")
            if k in v
        )
        d = dimension(a, ["Channel", "Campaign"])
        if d and "ROAS (x)" in v:
            by = a.df[a.m[d]]
            spend = a.cols["Advertising"].groupby(by).sum()
            eff = (a.cols["Ad revenue"].groupby(by).sum() / spend.where(spend > 0)).dropna()
            if len(eff) > 1:
                fact += f" {eff.idxmax()} led on return per ad spend at {eff.max():.2f}x."
        add(
            "Marketing",
            "Acquisition performance",
            fact,
            "Run a limited channel test and track incremental contribution after ad costs before shifting the budget.",
            "Contribution after ad spend",
            "Growth",
        )
    if "On-time delivery %" in v or "Completion %" in v:
        fact = " ".join(
            f"{k.removesuffix(' %')} was {amount(a, k, v[k])}."
            for k in ("On-time delivery %", "Completion %")
            if k in v
        )
        if "Delivered" in v and "On time" in v:
            late = a.cols["Delivered"] - a.cols["On time"]
            d = dimension(a, ["Region", "City", "Product"])
            if d and late.min() >= 0:
                by = late.groupby(a.df[a.m[d]]).sum()
                if len(by) and by.max() > 0:
                    fact += f" {by.idxmax()} had the most late deliveries ({num(by.max())})."
        add(
            "Operations",
            "Order fulfilment",
            fact,
            "Compare dispatch and delivery timestamps by route to isolate delays. Check order volumes before reallocating staff.",
            "Late orders and on-time rate",
            "Operations",
        )
    if "Attendance %" in v:
        add(
            "Operations",
            "Event turnout",
            f"{num(v['Attended'])} of {num(v['Booked'])} bookings checked in ({v['Attendance %']:.2f}%).",
            "Compare turnout by location and test a reminder before the next event. Track no-shows against the prior event.",
            "Attendance rate",
            "Event operations",
        )
    if not cards and v:
        key = next(iter(v))
        add(
            next(iter(a.sections)),
            "Available measure",
            f"{metric_name(a, key)} for this selection was {amount(a, key, v[key])}.",
            "Add a comparable earlier period or a target to assess performance.",
            metric_name(a, key),
            "Analyst",
        )
    return cards


def summary(a, obj):
    v = a.metrics()
    pk = profit_key(a)
    if "Revenue" in v:
        text = f"Revenue totalled {amount(a, 'Revenue', v['Revenue'])}."
        if pk:
            text += f" {metric_name(a, pk)} was {amount(a, pk, v[pk])}"
            if v["Revenue"] > 0:
                text += f" ({v[pk] / v['Revenue']:.2%} of revenue)"
            text += "."
        if "Revenue growth %" in v:
            s = a.series["Revenue"]
            text += f" Revenue changed by {v['Revenue growth %']:+.2f}% from {a.period(s.index[0])} to {a.period(s.index[-1])}."
        return text
    if a.findings:
        return a.findings[0]["fact"]
    if obj.get("text"):
        return f"The document contains {len(obj['text'].split()):,} extracted words. Search for a term to see the source passage."
    return f"This table has {len(a.df):,} rows. Review the numeric profile or map a column to a business measure on upload."


def reconcile(observed, reported):
    """Return an exact decimal gap in the source unit, to the displayed precision."""
    from decimal import ROUND_HALF_UP, Decimal

    quant = Decimal("0.01")
    x, y = [Decimal(str(k)).quantize(quant, rounding=ROUND_HALF_UP) for k in (observed, reported)]
    return float(x - y)
