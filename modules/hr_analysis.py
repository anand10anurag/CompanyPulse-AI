def calculate(a):
    c = a.cols
    sec = "HR"
    a.sums(sec, ["Hires", "Exits", "Applicants"])
    snapshots = a.df
    if "Employee ID" in a.m:
        emp = a.m["Employee ID"]
        if a.month is not None:
            snapshots = a.df[a.month == a.month.max()]
            a.notes.append("Employee counts and salary statistics use the latest available period.")
        snapshots = snapshots.dropna(subset=[emp]).drop_duplicates(emp, keep="last")
        if len(snapshots):
            a.add(sec, "Employees", len(snapshots))
            if "Status" in a.m and snapshots[a.m["Status"]].notna().all():
                status = snapshots[a.m["Status"]].astype(str).str.lower()
                if set(status) <= set(
                    ["active", "inactive", "left", "terminated", "resigned", "exited"]
                ):
                    a.add(sec, "Active employees", status.eq("active").sum())
    for k in ("Salary", "Satisfaction"):
        if k in c:
            a.add(sec, "Average " + k.lower(), snapshots[a.m[k]].mean())
    if {"Present days", "Working days"} <= c.keys():
        a.ratio(sec, "Staff attendance %", c["Present days"].sum(), c["Working days"].sum())
    if {"Hires", "Applicants"} <= c.keys():
        a.ratio(sec, "Hiring rate %", c["Hires"].sum(), c["Applicants"].sum())
    if {"Hires", "Exits"} <= c.keys():
        change = c["Hires"] - c["Exits"]
        a.add(sec, "Net hires", change.sum())
        if change.sum() < 0:
            a.actions.append("Exits exceed hires. Review exit reasons and open positions.")
        if "Opening" in c:
            if a.month is None and (
                len(a.df) > 1 and ("Date" in a.m or "Month" in a.m or "Quarter" in a.m)
            ):
                a.notes.append("Use YYYY-MM months for workforce calculations.")
                return
            import pandas as pd

            period = a.month if a.month is not None else pd.Series("snapshot", index=a.df.index)
            op = c["Opening"].groupby(period).sum().sort_index()
            end = (c["Opening"] + change).groupby(period).sum().sort_index()
            if (
                (end < 0).any()
                or (op < 0).any()
                or (len(op) > 1 and not (op.iloc[1:].values == end.iloc[:-1].values).all())
            ):
                a.notes.append(
                    "Headcount does not reconcile across periods. Check coverage and transfers."
                )
                return
            a.add(sec, "Closing headcount", end.iloc[-1])
            a.ratio(sec, "Attrition %", c["Exits"].sum(), ((op + end) / 2).mean())
            a.notes.append(
                "Attrition uses period exits divided by mean period midpoint headcount. Rows must represent distinct teams per period."
            )
    if "Employee ID" in a.m and a.month is not None and a.month.nunique() > 1:
        ids = a.df[a.m["Employee ID"]]
        if ids.notna().all():
            eligible = ids.notna()
            if "Status" in a.m:
                eligible = a.df[a.m["Status"]].astype(str).str.lower().eq("active")
            first = set(ids[eligible & (a.month == a.month.min())])
            last = set(ids[eligible & (a.month == a.month.max())])
            a.ratio(sec, "Employee retention %", len(first & last), len(first))
            a.notes.append(
                "Employee retention compares the first and last period rosters, using active status where provided."
            )
