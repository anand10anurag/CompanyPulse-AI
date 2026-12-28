def calculate(a):
    c = a.cols
    sec = "Financial"
    if not any(
        x in c
        for x in [
            "Revenue",
            "Expenses",
            "Profit",
            "Net profit",
            "Operating profit",
            "Gross profit",
            "Delivery",
            "Payroll",
            "COGS",
        ]
    ):
        return
    if "Expenses" not in a.m and {"Delivery", "Payroll", "Advertising"} <= c.keys():
        c["Expenses"] = c["Delivery"] + c["Payroll"] + c["Advertising"]
        a.notes.append("Estimated expenses include delivery, payroll and advertising only.")
    if "Revenue" in c:
        if "Expenses" in c and not any(k in a.m for k in ("Net profit", "Profit", "Operating profit")):
            c["Profit"] = c["Revenue"] - c["Expenses"]
            a.notes.append("Calculated profit equals revenue less available expenses.")
        if "COGS" in c and "Gross profit" not in a.m:
            c["Gross profit"] = c["Revenue"] - c["COGS"]
    a.sums(
        sec,
        [
            "Revenue",
            "Expenses",
            "Profit",
            "Gross profit",
            "Operating profit",
            "Net profit",
            "COGS",
            "Delivery",
            "Payroll",
        ],
    )
    for k in ["Profit", "Net profit", "Operating profit", "Gross profit"]:
        if k not in c:
            continue
        if "Revenue" in c:
            label = "Margin %" if k == "Profit" else k.replace(" profit", " margin %")
            a.ratio(sec, label, c[k].sum(), c["Revenue"].sum())
        if c[k].sum() < 0:
            a.actions.append(
                f"{k} is negative. Compare cost categories and pricing before changing staffing."
            )
    if "Expenses" in c and "Category" in a.m:
        g = c["Expenses"].groupby(a.df[a.m["Category"]]).sum()
        if len(g):
            a.actions.append(
                f"{g.idxmax()} has the highest total expenses ({g.max():,.2f}). Check supplier rates and volume."
            )
    if a.month is None:
        return
    for k in [
        "Revenue",
        "Expenses",
        "Profit",
        "Net profit",
        "Operating profit",
        "Gross profit",
        "Advertising",
    ]:
        if k not in c:
            continue
        s = c[k].groupby(a.month).sum().sort_index()
        a.series[k] = s
        if len(s) > 1 and k in ["Revenue", "Expenses"]:
            a.ratio(sec, k + " growth %", s.iloc[-1] - s.iloc[0], s.iloc[0])
            if s.iloc[0] > 0:
                a.notes.append(
                    f"{k} growth compares {a.period(s.index[-1])} with {a.period(s.index[0])} in the selection."
                )
        if "profit" in k.lower() and (s < 0).any():
            a.actions.append(
                f"Negative {k.lower()} in {', '.join(map(a.period, s[s < 0].index[:6]))}. Review those periods against adjacent periods."
            )
