import re

from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.pdfbase.pdfmetrics import stringWidth

from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
    CondPageBreak,
    PageBreak,
)

from .data_analyzer import fmt
from .context import MONEY, metric_name, num
from .decisions import breakdown, profit_key
from .decisions import summary as overview


# ============================================================
# REPORT COLOUR THEME
# ============================================================

navy = "#122F49"
teal = "#007D70"
muted = "#496579"
light = "#EAF5F3"
pale = "#F2F6F9"
white = "#FFFFFF"

hexcolor = colors.HexColor


# ============================================================
# CLEANED EXCEL FILE GENERATION
# ============================================================

def excel_file(df):

    wb = Workbook(write_only=True)

    ws = wb.create_sheet("Cleaned")

    ws.freeze_panes = "A2"

    ws.auto_filter.ref = (
        f"A1:{get_column_letter(len(df.columns))}"
        f"{len(df) + 1}"
    )

    for j, c in enumerate(df, 1):

        ws.column_dimensions[
            get_column_letter(j)
        ].width = min(
            46,
            max(len(c) + 6, 18)
        )

    def cell(v, header=False):

        if pd.isna(v):
            v = None

        if isinstance(v, str):

            v = re.sub(
                r"[\x00-\x08\x0b-\x0c\x0e-\x1f]",
                "",
                v
            )

            if len(v) > 32767:

                raise ValueError(
                    "Excel cells allow up to 32,767 characters. "
                    "Shorten the source field."
                )

        item = WriteOnlyCell(
            ws,
            value=v
        )

        if isinstance(v, str):

            item.data_type = "s"

        if header:

            item.font = Font(
                name="Calibri",
                bold=True,
                color="FFFFFF"
            )

            item.fill = PatternFill(
                "solid",
                fgColor="103552"
            )

        return item

    ws.append(
        [cell(k, True) for k in df]
    )

    for row in df.itertuples(
        index=False,
        name=None
    ):

        ws.append(
            [cell(v) for v in row]
        )

    out = BytesIO()

    wb.save(out)

    return out.getvalue()


# ============================================================
# TEXT FORMATTING
# ============================================================

def plain(value):

    return (
        str(value)
        .replace("₹", "INR ")
        .encode("cp1252", "replace")
        .decode("cp1252")
    )


def p(s, size=10, b=False, color=navy, right=False):

    style = ParagraphStyle(
        "label",
        fontName=(
            "Helvetica-Bold"
            if b
            else "Helvetica"
        ),
        fontSize=size,
        leading=size * 1.36,
        textColor=hexcolor(color),
        alignment=TA_RIGHT if right else TA_LEFT,
        splitLongWords=True,
    )

    return Paragraph(
        escape(
            plain(s)
        ).replace("\n", "<br/>"),
        style
    )


# ============================================================
# HIGHLIGHTED INSIGHT BOX
# ============================================================

def band(text):

    bar = Table(
        [[p(text, 10, False, navy)]],
        colWidths=[500]
    )

    bar.setStyle(
        TableStyle(
            [
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, -1),
                    hexcolor(light)
                ),
                (
                    "LINEBEFORE",
                    (0, 0),
                    (0, -1),
                    3,
                    hexcolor(teal)
                ),
                (
                    "LEFTPADDING",
                    (0, 0),
                    (-1, -1),
                    12
                ),
                (
                    "RIGHTPADDING",
                    (0, 0),
                    (-1, -1),
                    12
                ),
                (
                    "TOPPADDING",
                    (0, 0),
                    (-1, -1),
                    9
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    9
                ),
            ]
        )
    )

    return bar


# ============================================================
# PROFESSIONAL TABLE DESIGN
# ============================================================

def matrix(headers, data, widths):

    rows = [
        [
            p(s, 8, True, white, j > 0)
            for j, s in enumerate(headers)
        ]
    ]

    for line in data:

        rows.append(
            [
                p(
                    str(v)[:140],
                    8.5,
                    j == 1,
                    teal if j == 1 else navy,
                    j > 0
                )
                for j, v in enumerate(line)
            ]
        )

    t = Table(
        rows,
        colWidths=widths,
        repeatRows=1
    )

    t.setStyle(
        TableStyle(
            [
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, 0),
                    hexcolor(navy)
                ),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [hexcolor(pale), colors.white]
                ),
                (
                    "VALIGN",
                    (0, 0),
                    (-1, -1),
                    "MIDDLE"
                ),
                (
                    "LINEBELOW",
                    (0, -1),
                    (-1, -1),
                    0.5,
                    hexcolor("#CEDCE3")
                ),
                (
                    "TOPPADDING",
                    (0, 0),
                    (-1, -1),
                    5
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    5
                ),
            ]
        )
    )

    return t


# ============================================================
# FINANCIAL TREND CHART
# ============================================================

def chart(a):

    if not a.series:
        return None

    k = next(iter(a.series))

    s = a.series[k].tail(12)

    if len(s) < 2:
        return None

    hi = max(float(s.max()), 0)

    lo = min(float(s.min()), 0)

    span = hi - lo or 1

    step = 17 if len(s) > 6 else 21

    h = len(s) * step + 4

    g = Drawing(500, h)

    for i, (label, v) in enumerate(s.items()):

        key = plain(a.period(label))[:17]

        y = h - step * (i + 1) + 5

        g.add(
            String(
                2,
                y,
                key,
                fontName="Helvetica",
                fontSize=9,
                fillColor=hexcolor(muted)
            )
        )

        g.add(
            Rect(
                103,
                y - 2,
                287,
                10,
                strokeColor=None,
                fillColor=hexcolor(pale)
            )
        )

        g.add(
            Rect(
                103 + (min(0, v) - lo) * 287 / span,
                y - 2,
                abs(v) * 287 / span,
                10,
                strokeColor=None,
                fillColor=hexcolor(
                    (
                        teal
                        if i == len(s) - 1
                        else "#497999"
                    )
                    if v >= 0
                    else "#B55542"
                ),
            )
        )

        g.add(
            String(
                498,
                y,
                num(v),
                fontSize=9,
                textAnchor="end",
                fontName="Helvetica-Bold",
                fillColor=hexcolor(navy),
            )
        )

    return g


# ============================================================
# DYNAMIC BUSINESS ANALYSIS
# ============================================================

def visual_review(a):

    if "Revenue" in a.cols or a.df.empty:
        return None

    # ========================================================
    # OPERATIONS ANALYTICS
    # ========================================================

    if (
        {"Units", "Delivered"} <= a.cols.keys()
        and a.month is not None
        and re.sub(
            "[^a-z]",
            "",
            a.m["Units"].lower()
        ) == "unitsproduced"
    ):

        values = pd.DataFrame(
            {
                k: a.cols[k]
                for k in ("Units", "Delivered")
            }
        ).groupby(a.month).sum()

        if (
            len(values) < 2
            or values.min().min() < 0
        ):
            return None

        d = values.tail(6)

        labels = [
            a.period(k)
            for k in d.index
        ]

        prod = d["Units"]

        sent = d["Delivered"]

        delta = prod - sent

        peak = int(
            sent.values.argmax()
        )

        i = int(
            delta.abs().values.argmax()
        )

        gap = delta.iloc[i]

        summary = (
            f"Deliveries peaked at "
            f"{num(sent.iloc[peak])} "
            f"in {labels[peak]}."
        )

        if peak:

            summary += (
                f" That was "
                f"{num(sent.iloc[peak] - sent.iloc[peak - 1])} "
                f"more than in {labels[peak - 1]}."
            )

        detail = (
            (
                f"{labels[i]} had the largest gap. "
                + (
                    "Production exceeded deliveries"
                    if gap > 0
                    else "Deliveries exceeded production"
                )
                + f" by {num(abs(gap))} units."
            )
            if gap
            else
            "Production matched deliveries in every period shown."
        )

        rows = [
            [
                k,
                num(x),
                num(y),
                num(x - y)
            ]
            for k, x, y in zip(
                labels,
                prod,
                sent
            )
        ]

        return dict(
            title="Production and deliveries",
            labels=labels,

            series=[
                ("Produced", prod),
                ("Delivered", sent)
            ],

            summary=summary,

            headers=[
                a.grain,
                "Produced",
                "Delivered",
                "Produced - delivered"
            ],

            rows=rows,

            fact=detail,

            owner="Operations",

            measure="absolute gap by period",

            action=(
                f"Compare dispatch and handover dates "
                f"for {labels[i]} before changing "
                "production plans. The gap alone "
                "cannot establish a delay."
            ),

            scope=(
                f"Latest {len(d)} periods"
                if len(d) < len(values)
                else "All periods"
            ),
        )

    # ========================================================
    # MARKETING ANALYTICS
    # ========================================================

    if (
        "Channel" in a.m
        and {"Advertising", "Ad revenue"} <= a.cols.keys()
    ):

        group = (
            a.df[a.m["Channel"]]
            .astype("string")
            .fillna("Unknown")
        )

        spend = (
            a.cols["Advertising"]
            .groupby(group)
            .sum()
        )

        earned = (
            a.cols["Ad revenue"]
            .groupby(group)
            .sum()
        )

        roas = (
            earned / spend.where(spend > 0)
        ).dropna().sort_values(
            ascending=False
        )

        if len(roas) < 2 or roas.min() < 0:
            return None

        data = roas.head(6)

        return dict(
            title="Return on ad spend by channel",

            labels=list(data.index),

            series=[
                ("ROAS (x)", data)
            ],

            summary=(
                f"{data.index[0]} led with "
                f"{data.iloc[0]:.2f}x "
                "return on ad spend."
            ),

            headers=[
                "Channel",
                "Ad spend",
                "Ad revenue",
                "ROAS"
            ],

            rows=[
                [
                    k,
                    num(spend[k]),
                    num(earned[k]),
                    f"{v:.2f}x"
                ]
                for k, v in data.items()
            ],

            fact=(
                f"{spend.idxmax()} received the most "
                f"ad spend ({num(spend.max())}). "
                "ROAS does not measure profit."
            ),

            owner="Marketing",

            measure=(
                "incremental contribution "
                "after ad spend"
            ),

            action=(
                "Compare contribution margins and "
                "attribution windows before moving "
                "budget between channels."
            ),

            scope="Top channels with positive spend",
        )

    # ========================================================
    # HR ANALYTICS
    # ========================================================

    if "Hires" in a.cols:

        field = next(
            (
                k for k in (
                    "Category",
                    "Department",
                    "Region"
                )
                if k in a.m
            ),
            None
        )

        if not field:
            return None

        group = (
            a.df[a.m[field]]
            .astype("string")
            .fillna("Unknown")
        )

        hires = (
            a.cols["Hires"]
            .groupby(group)
            .sum()
            .sort_values(ascending=False)
        )

        if (
            len(hires) < 2
            or hires.sum() <= 0
            or hires.min() < 0
        ):
            return None

        data = hires.head(6)

        return dict(
            title="Hiring by " + field.lower(),

            labels=list(data.index),

            series=[
                ("Hires", data)
            ],

            summary=(
                f"{data.index[0]} accounted for "
                f"{data.iloc[0] / hires.sum():.2%} "
                "of all hires."
            ),

            headers=[
                field,
                "Hires",
                "Share of hires"
            ],

            rows=[
                [
                    k,
                    num(v),
                    f"{v / hires.sum():.2%}"
                ]
                for k, v in data.items()
            ],

            fact=(
                "The two largest groups accounted for "
                f"{data.iloc[:2].sum() / hires.sum():.2%} "
                "of hires."
            ),

            owner="HR",

            measure=(
                "vacancy fill rate by "
                + field.lower()
            ),

            action=(
                "Compare hiring with approved vacancies "
                "and applicant counts before assessing "
                "recruitment effectiveness."
            ),

            scope="Top groups by hires",
        )

    return None


# ============================================================
# COMPARISON BAR CHART
# ============================================================

def comparison_plot(info):

    series = info["series"]

    step = 26 if len(series) > 1 else 22

    height = len(info["labels"]) * step + 25

    graph = Drawing(500, height)

    peak = max(
        max(vec)
        for _, vec in series
    ) or 1

    def bar(x, y, w, h, c):

        graph.add(
            Rect(
                x,
                y,
                float(w),
                h,
                fillColor=hexcolor(c),
                strokeColor=None
            )
        )

    def label(x, y, txt, c=muted):

        graph.add(
            String(
                x,
                y,
                plain(txt),
                fontName="Helvetica",
                fontSize=9,
                fillColor=hexcolor(c)
            )
        )

    label(
        1,
        height - 11,
        info["scope"]
    )

    for j, ((name, vec), color) in enumerate(
        zip(
            series,
            [teal, "#5279AB"]
        )
    ):

        bar(
            314 + j * 95,
            height - 11,
            10,
            8,
            color
        )

        label(
            329 + j * 95,
            height - 11,
            name
        )

        for i, key in enumerate(info["labels"]):

            y = height - 21 - step * (i + 1)

            if not j:

                short = plain(key)[:30]

                while stringWidth(
                    short,
                    "Helvetica",
                    9
                ) > 102:

                    short = short[:-1]

                label(
                    1,
                    y + step / 2 - 3,
                    short + (
                        "..."
                        if short != plain(key)
                        else ""
                    ),
                    navy
                )

            level = y + (
                13 - 9 * j
                if len(series) > 1
                else 6
            )

            bar(
                117,
                level,
                378,
                7,
                pale
            )

            bar(
                117,
                level,
                378 * vec.iloc[i] / peak,
                7,
                color
            )

    return graph


# ============================================================
# MAIN PDF REPORT GENERATOR
# ============================================================

def report(name, rid, version, created, obj, a, opts, draft=""):

    buf = BytesIO()

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=41.5,
        rightMargin=41.5,
        topMargin=72,
        bottomMargin=53,
        title="CompanyPulse AI | " + plain(name),
        author="CompanyPulse AI",
    )

    # ========================================================
    # PDF HEADER AND FOOTER
    # ========================================================

    def header(c, doc):

        c.saveState()

        c.setFillColor(
            hexcolor(navy)
        )

        c.rect(
            0,
            790,
            596,
            52,
            stroke=0,
            fill=1
        )

        c.setFillColor(
            hexcolor("#67E0CC")
        )

        for i, h in enumerate(
            [7, 17, 11, 20]
        ):

            c.roundRect(
                48 + 5 * i,
                806,
                3.5,
                h,
                1,
                stroke=0,
                fill=1
            )

        c.setFillColor(colors.white)

        c.setFont(
            "Helvetica-Bold",
            13
        )

        c.drawString(
            76,
            811,
            "CompanyPulse AI"
        )

        c.setFont(
            "Helvetica",
            8
        )

        c.drawRightString(
            548,
            811,
            f"EXECUTIVE REPORT     /     "
            f"V{version}     /     {created[:10]}"
        )

        c.setStrokeColor(
            hexcolor("#C5D5DF")
        )

        c.line(
            48,
            45,
            548,
            45
        )

        c.setFont(
            "Helvetica",
            8
        )

        c.setFillColor(
            hexcolor(muted)
        )

        c.drawString(
            48,
            29,
            "Report ID   "
            + rid
            + "    /    "
            + (
                "Includes Gemini draft"
                if draft
                else "Local analysis"
            )
        )

        c.drawRightString(
            548,
            29,
            "Page  " + str(doc.page)
        )

        c.restoreState()

    def gap(n):

        return Spacer(1, n)

    story = []

    # ========================================================
    # SECTION FORMATTING
    # ========================================================

    def subsection(title, body):

        story.extend(
            [
                CondPageBreak(78),
                gap(14),
                p(title, 12, True, navy),
                gap(6),
                body
            ]
        )

    def heading(text, small):

        story.extend(
            [
                p(small.upper(), 8, True, teal),
                gap(4),
                p(text, 19, True),
                gap(9)
            ]
        )

    # ========================================================
    # REPORT OVERVIEW
    # ========================================================

    v = a.metrics()

    pk = profit_key(a)

    unit = a.unit or "source units"

    title = (
        Path(name)
        .stem
        .replace("_", " ")
        .strip()
    )

    heading(
        title[:95],
        "Performance overview"
        if v
        else "Source review"
    )

    source_line = (
        f"{name}   /   {obj['source']}"
    )

    if any(k in MONEY for k in v):

        source_line += (
            f"   /   Amounts in {unit}"
        )

    visual = visual_review(a)

    findings = list(a.findings)

    if visual:

        findings = [
            dict(
                title="What to review",
                fact=visual["fact"],
                next=visual["action"],
                owner=visual["owner"],
                measure=visual["measure"],
            )
        ] + [
            x for x in findings
            if x["title"] not in (
                "Available measure",
                "Acquisition performance"
            )
        ]

    story.extend(
        [
            p(
                source_line,
                8.5,
                False,
                muted
            ),

            gap(11),

            band(
                visual["summary"]
                if visual
                else overview(a, obj)
            ),
        ]
    )

    # ========================================================
    # KEY PERFORMANCE INDICATORS
    # ========================================================

    main = [
        k for k in (
            "Revenue",
            pk,
            "Margin %",
            "Net margin %",
            "Operating margin %",
            "Gross margin %",
            "Expenses",
            "Closing headcount",
            "Attrition %",
            "ROAS (x)",
            "On-time delivery %",
        )
        if k and k in v
    ]

    main = list(
        dict.fromkeys(
            main + list(v)
        )
    )[:3]

    production = bool(
        visual
        and visual["title"] == "Production and deliveries"
    )

    if production:

        main = [
            "Units",
            "Delivered",
            "Gap"
        ]

        v["Gap"] = (
            v["Units"] - v["Delivered"]
        )

    if main:

        t = Table(
            [
                [
                    p(
                        {
                            "Units": "Produced",
                            "Gap": "Produced - delivered"
                        }.get(k, k)
                        if production
                        else metric_name(a, k),
                        9,
                        True,
                        teal,
                    )
                    for k in main
                ],

                [
                    p(
                        fmt(k, v[k]),
                        15
                        if len(fmt(k, v[k])) < 15
                        else 10,
                        True
                    )
                    for k in main
                ],
            ],

            colWidths=[
                500 / len(main)
            ] * len(main),
        )

        t.setStyle(
            TableStyle(
                [
                    (
                        "BACKGROUND",
                        (0, 0),
                        (-1, -1),
                        hexcolor(pale)
                    ),
                    (
                        "INNERGRID",
                        (0, 0),
                        (-1, -1),
                        1,
                        colors.white
                    ),
                    (
                        "LEFTPADDING",
                        (0, 0),
                        (-1, -1),
                        10
                    ),
                    (
                        "TOPPADDING",
                        (0, 0),
                        (-1, 0),
                        7
                    ),
                    (
                        "BOTTOMPADDING",
                        (0, -1),
                        (-1, -1),
                        7
                    ),
                ]
            )
        )

        story.extend(
            [
                gap(10),
                t
            ]
        )

    # ========================================================
    # DYNAMIC BUSINESS CHARTS AND TABLES
    # ========================================================

    if visual:

        n = len(
            visual["headers"]
        )

        widths = (
            [155]
            + [345 / (n - 1)] * (n - 1)
        )

        story.append(
            KeepTogether(
                [
                    gap(14),

                    p(
                        visual["title"],
                        12,
                        True
                    ),

                    gap(5),

                    comparison_plot(visual),

                    gap(6),

                    matrix(
                        visual["headers"],
                        visual["rows"],
                        widths
                    ),
                ]
            )
        )

    # ========================================================
    # FINANCIAL CHARTS
    # ========================================================

    fig = chart(a) if not visual else None

    if fig:

        first = next(
            iter(a.series)
        )

        subsection(
            metric_name(a, first)
            + " by "
            + a.grain.lower()
            + (
                "   (latest 12)"
                if len(a.series[first]) > 12
                else ""
            ),
            fig
        )

    # ========================================================
    # REVENUE BREAKDOWN
    # ========================================================

    g = breakdown(a)

    if len(g) > 1:

        groupname = g.index.name

        headers = [groupname] + [
            metric_name(a, pk)
            if k == "Profit"
            else {
                "Latest change": "Revenue change",
                "Margin %": "Margin",
                "Share %": "Share"
            }.get(k, k)
            for k in g
        ]

        cols = (
            [190]
            + [310 / len(g.columns)]
            * len(g.columns)
        )

        rows = [
            [label]
            + [
                fmt(k, vv)
                if pd.notna(vv)
                else "n/a"
                for k, vv in vals.items()
            ]
            for label, vals in g.head(10).iterrows()
        ]

        subsection(
            "Revenue by "
            + groupname.lower()
            + (
                "   (top 10)"
                if len(g) > 10
                else ""
            ),
            matrix(
                headers,
                rows,
                cols
            )
        )

        if "Latest change" in g:

            z = a.series["Revenue"]

            story.extend(
                [
                    gap(5),

                    p(
                        f"Revenue change compares "
                        f"{a.period(z.index[-1])} "
                        f"with {a.period(z.index[-2])}. "
                        "Share uses the entire selection.",
                        8.5,
                        False,
                        muted
                    ),
                ]
            )

    # ========================================================
    # NUMERICAL DATA PROFILING
    # ========================================================

    if not a.sections and not a.df.empty:

        stats = [
            [
                k,
                num(y.mean()),
                num(y.min()),
                num(y.max())
            ]
            for k, y in (
                a.df.select_dtypes(include="number")
                .iloc[:, :15]
                .items()
            )
            if y.count()
        ]

        if stats:

            subsection(
                "Numeric profile",

                matrix(
                    [
                        "Column",
                        "Mean",
                        "Min",
                        "Max"
                    ],

                    stats,

                    [
                        200,
                        100,
                        100,
                        100
                    ]
                )
            )

    # ========================================================
    # ADDITIONAL BUSINESS INDICATORS
    # ========================================================

    extras = [
        (area, k, val)
        for area, metrics in a.sections.items()
        for k, val in metrics.items()
        if k not in main
    ]

    if (
        "Revenue growth %" in v
        and len(
            a.series.get("Revenue", [])
        ) > 2
    ):

        latest = a.series["Revenue"]

        if latest.iloc[-2] > 0:

            extras.insert(
                1,
                (
                    "Financial",

                    f"{a.period(latest.index[-2])} "
                    f"to {a.period(latest.index[-1])} "
                    "revenue %",

                    100 * (
                        latest.iloc[-1]
                        / latest.iloc[-2]
                        - 1
                    ),
                )
            )

    if extras:

        rows = []

        for i in range(
            0,
            len(extras),
            2
        ):

            row = []

            for area, k, val in extras[i:i + 2]:

                label = metric_name(a, k)

                if k.endswith("growth %"):

                    s = a.series[
                        k.split()[0]
                    ]

                    label = (
                        f"{a.period(s.index[0])} "
                        f"to {a.period(s.index[-1])} "
                        f"{k.split()[0].lower()}"
                    )

                row.extend(
                    [
                        p(
                            label,
                            9,
                            False,
                            muted
                        ),

                        p(
                            fmt(k, val),
                            10,
                            True,
                            navy,
                            True
                        )
                    ]
                )

            rows.append(
                row + [""] * (4 - len(row))
            )

        t = Table(
            rows,
            colWidths=[
                150,
                100,
                150,
                100
            ]
        )

        t.setStyle(
            TableStyle(
                [
                    (
                        "ROWBACKGROUNDS",
                        (0, 0),
                        (-1, -1),
                        [
                            hexcolor(pale),
                            colors.white
                        ]
                    ),

                    (
                        "VALIGN",
                        (0, 0),
                        (-1, -1),
                        "MIDDLE"
                    ),
                ]
            )
        )

        subsection(
            "Additional indicators",
            t
        )

    # ========================================================
    # PDF SOURCE EXCERPT
    # ========================================================

    if (
        obj.get("text")
        and opts.get("excerpts", "yes") == "yes"
    ):

        subsection(
            "Source excerpt",
            p(
                obj["text"][:950],
                9
            )
        )

    # ========================================================
    # FINDINGS AND ACTION PLAN
    # ========================================================

    if findings:

        if len(g) > 1 and len(v) < 14:

            story.append(
                PageBreak()
            )

            heading(
                "Findings and action plan",
                "Management review"
            )

        else:

            story.extend(
                [
                    gap(16),

                    p(
                        "Findings and action plan",
                        14,
                        True
                    )
                ]
            )

        story.append(
            p(
                "The figures below come from "
                "the saved selection. Owners and "
                "actions are suggestions for review.",
                9,
                False,
                muted
            )
        )

        for i, x in enumerate(
            findings,
            1
        ):

            story.append(
                KeepTogether(
                    [
                        gap(14),

                        p(
                            f"{i:02d}    {x['title']}",
                            12,
                            True,
                            teal
                        ),

                        gap(3),

                        p(
                            x["fact"],
                            10
                        ),

                        gap(4),

                        p(
                            x["next"],
                            9.5,
                            False,
                            navy
                        ),

                        gap(4),

                        p(
                            f"Owner   {x['owner']}      /      "
                            f"Track   {x['measure']}",
                            8.5,
                            True,
                            muted
                        ),
                    ]
                )
            )

    # ========================================================
    # DATA QUALITY AND VALIDATION
    # ========================================================

    q = obj["quality"]

    stats = q["after"]

    qc = (
        f"{q['before']['Rows']:,} input rows, "
        f"{stats['Rows']:,} retained. "
        f"{stats['Columns']:,} columns, "
        f"{stats['Missing cells']:,} missing cells "
        f"and {stats['Duplicates']:,} duplicate rows "
        "after cleaning."
    )

    if a.df.empty:

        qc = (
            "Text-only source. "
            "No numeric table was selected."
        )

    if stats["Duplicates"]:

        qc += (
            " Review repeated records "
            "before relying on totals."
        )

    subsection(
        "Data quality and scope",
        band(qc)
    )

    notes = list(
        dict.fromkeys(
            a.notes
            + q["notes"]
            + [
                t for t in a.actions
                if not any(
                    t == x["next"]
                    for x in a.findings
                )
            ]
        )
    )

    for t in notes[:12]:

        story.extend(
            [
                gap(5),
                p(
                    t,
                    9,
                    False,
                    muted
                )
            ]
        )

    # ========================================================
    # MANAGEMENT PRIORITY
    # ========================================================

    if findings and not visual:

        mainpoint = next(
            (
                x for x in findings
                if x["title"] == "Margin gap"
            ),
            findings[0]
        )

        story.extend(
            [
                KeepTogether(
                    [
                        gap(14),

                        p(
                            "Management priority",
                            11,
                            True,
                            teal
                        ),

                        gap(3),

                        p(
                            "Ask the "
                            + mainpoint["owner"].lower()
                            + " team to report back on "
                            + mainpoint["measure"].lower()
                            + " at the next review.",
                            10
                        ),
                    ]
                )
            ]
        )

    # ========================================================
    # GEMINI AI EXECUTIVE SUMMARY
    # ========================================================

    if draft:

        story.append(
            PageBreak()
        )

        heading(
            "Gemini interpretation",
            "Draft for review"
        )

        story.append(
            p(
                "Check each claim against the numbered "
                "evidence. Suggestions require human review.",
                9
            )
        )

        for part in draft.splitlines():

            if part.strip():

                story.extend(
                    [
                        gap(5),

                        p(
                            part[:5400],
                            10,
                            part.strip().lower()
                            in (
                                "executive summary",
                                "suggested actions",
                                "observations"
                            ),
                        ),
                    ]
                )

        # ====================================================
        # SUPPORTING EVIDENCE TABLE
        # ====================================================

        from .ai_insights import evidence

        facts = evidence(
            a,
            obj
        ).splitlines()

        used = set(
            re.findall(
                r"\[E\d+\]",
                draft
            )
        )

        story.extend(
            [
                gap(15),

                p(
                    "Supporting evidence",
                    12,
                    True,
                    teal
                )
            ]
        )

        rows = [
            [
                p(
                    "Ref.",
                    9,
                    True,
                    white
                ),

                p(
                    "Calculated evidence",
                    9,
                    True,
                    white
                )
            ]
        ]

        for text in facts:

            tag, _, value = text.partition(" ")

            if tag in used:

                if value.startswith(
                    "Production period |"
                ):

                    value = value.replace(
                        "Production period | ",
                        ""
                    ).replace(
                        " | Production minus deliveries",
                        "\nProduced - delivered"
                    )

                for pos in range(
                    0,
                    len(value),
                    650
                ):

                    rows.append(
                        [
                            p(
                                tag,
                                8.5,
                                True,
                                teal
                            ),

                            p(
                                value[pos:pos + 650],
                                8.5
                            )
                        ]
                    )

        if len(rows) > 1:

            table = Table(
                rows,
                colWidths=[
                    47,
                    453
                ],
                repeatRows=1
            )

            table.setStyle(
                TableStyle(
                    [
                        (
                            "BACKGROUND",
                            (0, 0),
                            (-1, 0),
                            hexcolor(navy)
                        ),

                        (
                            "ROWBACKGROUNDS",
                            (0, 1),
                            (-1, -1),
                            [
                                hexcolor(pale),
                                colors.white
                            ]
                        ),

                        (
                            "TOPPADDING",
                            (0, 0),
                            (-1, -1),
                            5
                        ),

                        (
                            "BOTTOMPADDING",
                            (0, 0),
                            (-1, -1),
                            5
                        ),

                        (
                            "VALIGN",
                            (0, 0),
                            (-1, -1),
                            "TOP"
                        ),
                    ]
                )
            )

            story.extend(
                [
                    gap(7),
                    table
                ]
            )

    # ========================================================
    # FINAL PDF GENERATION
    # ========================================================

    doc.build(
        story,
        onFirstPage=header,
        onLaterPages=header
    )

    return buf.getvalue()