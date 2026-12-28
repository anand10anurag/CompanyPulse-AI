def calculate(a):
    c = a.cols
    sec = "Marketing"
    a.sums(
        sec,
        [
            "Advertising",
            "Clicks",
            "Conversions",
            "Ad revenue",
            "New customers",
            "Acquisition costs",
            "Ad contribution",
        ],
    )
    for k, x, y, scale in [
        ("Conversion %", "Conversions", "Clicks", 100),
        ("Cost per acquisition", "Advertising", "Conversions", 1),
        ("Customer acquisition cost", "Acquisition costs", "New customers", 1),
        ("ROAS (x)", "Ad revenue", "Advertising", 1),
        ("Ad spend / revenue %", "Advertising", "Revenue", 100),
    ]:
        if x in c and y in c:
            a.ratio(sec, k, c[x].sum(), c[y].sum(), scale)
    if "Advertising" in c:
        if "Ad contribution" in c:
            net = c["Ad contribution"].sum() - c["Advertising"].sum()
            a.ratio(sec, "Marketing ROI %", net, c["Advertising"].sum())
            if net < 0:
                a.actions.append(
                    "Campaign contribution falls short of advertising costs. Test a smaller audience before expanding spend."
                )
        else:
            a.notes.append(
                "ROI needs incremental contribution before ad spend. Sales alone cannot establish return."
            )
