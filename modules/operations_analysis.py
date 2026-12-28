def calculate(a):
    c = a.cols
    sec = "Operations"
    a.sums(
        sec,
        [
            "Operating costs",
            "Orders",
            "Completed",
            "Delivered",
            "On time",
            "Units",
            "Booked",
            "Attended",
        ],
    )
    for k, x, y, scale in [
        ("Completion %", "Completed", "Orders", 100),
        ("On-time delivery %", "On time", "Delivered", 100),
        ("Utilisation %", "Used capacity", "Capacity", 100),
        ("Units per labor hour", "Units", "Labor hours", 1),
        ("Attendance %", "Attended", "Booked", 100),
    ]:
        if x in c and y in c:
            a.ratio(sec, k, c[x].sum(), c[y].sum(), scale)
            if scale == 100 and (c[x] > c[y]).any():
                a.notes.append(f"Check {x}. Some values exceed {y}.")
    if "Processing hours" in c:
        a.add(sec, "Mean processing hours", c["Processing hours"].mean())
    if "On time" in c and "Delivered" in c:
        late = c["Delivered"].sum() - c["On time"].sum()
        if late > 0:
            a.actions.append(
                f"{late:,.0f} deliveries missed the on-time target. Compare dispatch records across locations."
            )
