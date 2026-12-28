"""Bounded, local question types, with no Python or SQL execution."""

import re

from .context import amount, metric_name
from .data_analyzer import analyze, comparisons
from .decisions import GROUPS, breakdown, change, dimension, profit_key, summary


def suggestions(a, obj):
    if obj.get("text") and a.df.empty:
        return ["Summarise this report", "Find revenue", "Find expenses"]
    dim = dimension(a)
    if "Revenue" in a.cols:
        return [
            "What is my total revenue?",
            f"Which {dim.lower()} has the highest margin?"
            if dim and profit_key(a)
            else "What should management improve?",
            f"Compare performance by {a.grain.lower()}" if a.series else "Summarise this report",
        ]
    return [
        "Summarise this report",
        "What should management improve?",
        next(iter(a.metrics()), "Find costs"),
    ]


def match(text, word):
    return re.search(r"(?<!\w)" + re.escape(str(word).lower()) + r"(?!\w)", text) is not None


def local(a, obj, question):
    q = question.lower().strip()
    for src, dst in {
        "munafa": "profit",
        "kamai": "revenue",
        "kharcha": "expenses",
        "sabse zyada": "highest",
        "sabse jyada": "highest",
        "sabse kam": "lowest",
        "behtar": "highest",
        "sudhar": "improve",
        "bikri": "revenue",
        "sales": "revenue",
        "growth rate": "growth",
        "qoq": "latest change",
        "worst": "lowest",
        "best": "highest",
    }.items():
        q = re.sub(r"\b" + src + r"\b", dst, q)
    if "summar" in q or "overview" in q:
        return "\n".join(
            dict.fromkeys(
                [summary(a, obj)]
                + [x["fact"] for x in a.findings[:3]]
                + ([obj["text"][:500]] if obj.get("text") else [])
            )
        )
    if any(x in q for x in ["improve", "recommend", "action plan", "next steps", "kya kare"]):
        if a.findings:
            return "\n\n".join(x["fact"] + " Suggested action: " + x["next"] for x in a.findings[:4])
    missing = "I can't verify that from the selected file. Try a suggested question or review the available columns."
    # Resolve known time labels and group names before answering a scoped question.
    mask = None
    scoped = []
    for d in GROUPS:
        if d not in a.m:
            continue
        column = a.df[a.m[d]].astype("string")
        names = column.dropna().unique()
        if len(names) > 500:
            continue
        hits = [x for x in names if len(str(x)) > 1 and match(q, x)]
        hits = [x for x in hits if not any(x != y and str(x).lower() in str(y).lower() for y in hits)]
        if len(hits) > 1:
            return "Select one group per question, or ask for a full ranking by " + d.lower() + "."
        if hits:
            test = column.eq(hits[0])
            mask = test if mask is None else mask & test
            scoped.append(str(hits[0]))
    if a.month is not None:
        datehits = [d for d in sorted(a.month.unique()) if match(q, a.period(d)) or match(q, d)]
        quarters = re.findall(r"\bq[1-4]\b", q)
        if not datehits and quarters:
            if re.search(r"\bfy\s*\d+\b|\b(?:19|20)\d{2}\b", q):
                return missing
            datehits = [
                d
                for d in sorted(a.month.unique())
                if any(match(a.period(d).lower(), x) for x in quarters)
            ]
            if not datehits:
                return missing
        if not datehits and re.search(
            r"\b(?:19|20)\d\d\b|\bfy\s*\d+\b|\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b",
            q,
        ):
            return "Use the period as shown in the chart, e.g. " + a.period(a.month.iloc[0]) + "."
        if datehits:
            test = a.month.isin(datehits)
            mask = test if mask is None else mask & test
            scoped.extend(a.period(x) for x in datehits)
            if len(datehits) > 1:
                q += " compare"
    if mask is not None:
        if not mask.any():
            return missing
        a = analyze(a.df[mask], a.m)
    prefix = (" / ".join(scoped) + "\n") if scoped else ""
    dim = next((k for k in GROUPS if re.search(r"\b" + k.lower() + r"s?\b", q)), None)
    pk = profit_key(a)
    key = next(
        (
            k
            for k in (
                "Margin",
                "Expenses",
                "Operating profit",
                "Net profit",
                "Gross profit",
                "Profit",
                "Ad revenue",
                "Revenue",
                "Advertising",
                "Hires",
                "Exits",
                "Orders",
                "Conversions",
                "Clicks",
                "Delivered",
                "Applicants",
            )
            if match(q, k.rstrip("s")) or match(q, k)
        ),
        None,
    )
    if key == "Profit":
        key = pk or "Profit"
    if key in ("Operating profit", "Gross profit") and key not in a.cols:
        return missing
    if "net profit" in q and "Net profit" not in a.cols:
        return "Net profit is unavailable. Check the profit basis in the source."
    if "why" in q or "kyu" in q or "kyon" in q:
        fact = change(a, key or "Revenue")
        return (
            prefix
            + (fact + " " if fact else "")
            + "The file cannot establish a cause. Compare price, volume and costs for the same periods."
        )
    if "compare" in q or "trend" in q or "monthly" in q or "quarterly" in q:
        if key == "Margin" and profit_key(a) and "Revenue" in a.series and profit_key(a) in a.series:
            rates = 100 * a.series[profit_key(a)] / a.series["Revenue"].where(a.series["Revenue"] > 0)
            return (
                prefix
                + "Margin by "
                + a.grain.lower()
                + "\n"
                + "\n".join(f"{a.period(d)}  {v:.2f}%" for d, v in rates.dropna().tail(18).items())
            )
        if a.series and not dim:
            result = [
                f"{metric_name(a, k)} by {a.grain.lower()}\n"
                + "\n".join(f"{a.period(d)}  {amount(a, k, v)}" for d, v in s.tail(18).items())
                for k, s in a.series.items()
                if not key or k == key
            ]
            if result:
                return prefix + "\n\n".join(result)
    if "growth" in q or "latest change" in q:
        key = key or "Revenue"
        if "yoy" in q or "year over year" in q:
            return "Year-on-year change requires matching periods in two years. Compare the labelled periods instead."
        if "latest" in q:
            return prefix + (change(a, key) or missing)
        s = a.series.get(key)
        if s is not None and len(s) > 1 and s.iloc[0] > 0:
            return (
                prefix
                + f"{metric_name(a, key)} changed by {s.iloc[-1] / s.iloc[0] - 1:.2%} from {a.period(s.index[0])} to {a.period(s.index[-1])}."
            )
        return missing
    rank = any(
        x in q for x in ("highest", "lowest", "top ", "rank", "by ", "largest", "smallest", "leading")
    )
    if rank or (dim and dim in a.m and not scoped and "segment profit" not in q):
        dim = dim or dimension(a)
        if dim not in a.m:
            return missing
        key = key or "Revenue"
        if key == "Margin":
            g = breakdown(a, dim).get("Margin %")
        else:
            g = comparisons(a, a.m[dim], key)
        if g is None or g.dropna().empty:
            return missing
        g = g.dropna().sort_values(ascending="lowest" in q or "smallest" in q)
        return (
            prefix
            + f"{metric_name(a, key)} by {dim.lower()} (up to 10)\n"
            + "\n".join(
                f"{i}   {amount(a, key, v)}" + ("%" if key == "Margin" else "")
                for i, v in g.head(10).items()
            )
        )
    if not re.search(r"\b(?:in|for|of|from)\s+\w+", q) or scoped:
        hits = []
        for k, v in a.metrics().items():
            label = k.lower().removesuffix(" %").replace(" (x)", "")
            if (
                label in q
                or (key == k)
                or any(
                    t in q and t in label
                    for t in [
                        "attrition",
                        "retention",
                        "margin",
                        "salary",
                        "attendance",
                        "headcount",
                        "roi",
                        "roas",
                        "conversion",
                    ]
                )
            ):
                if "growth" not in k and (key != "Margin" or "margin" in k.lower()):
                    hits.append(f"{metric_name(a, k)}: {amount(a, k, v)}")
        if hits:
            return (prefix or "Full file\n") + "\n".join(hits)
    if obj["text"]:
        terms = set(re.findall(r"\w{4,}", q)) - {
            "what",
            "does",
            "which",
            "from",
            "when",
            "that",
            "with",
            "this",
            "where",
        }
        hits = []
        page = ""
        for line in obj["text"].splitlines():
            if line.startswith("Page "):
                page = line
            score = sum(w in line.lower() for w in terms)
            if score:
                hits.append((score, page + " / " + line))
        if hits:
            return "Matching excerpts\n" + "\n".join(x[1] for x in sorted(hits, reverse=True)[:6])
    return "I can’t determine that from the available fields with local search. Try a KPI name, a suggested question or a keyword from the PDF."
