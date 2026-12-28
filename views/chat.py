"""CompanyPulse AI - Intelligent Business Chatbot."""

import json
import re

import pandas as pd
import streamlit as st

from modules import database as db

from modules.ai_insights import (
    consent,
    consume,
    evidence,
    failure,
    gemini,
    request_text,
)

from modules.chatbot import local, match, suggestions
from modules.context import amount
from modules.data_analyzer import analyze
from modules.decisions import GROUPS, dimension, profit_key
from modules.ui import selected, title


# ============================================================
# ENGLISH AND HINGLISH KEYWORD MAPPING
# ============================================================

ALIASES = {
    "Net profit": (
        "net profit",
        "net income",
        "net munafa"
    ),

    "Gross profit": (
        "gross profit",
    ),

    "Operating profit": (
        "operating profit",
    ),

    "ROAS": (
        "roas",
        "return on ad spend"
    ),

    "Ad revenue": (
        "ad revenue",
        "attributed revenue"
    ),

    "Advertising": (
        "ad spend",
        "advertising",
        "marketing spend"
    ),

    "Revenue": (
        "revenue",
        "sales",
        "bikri",
        "kamai"
    ),

    "Profit": (
        "profit",
        "munafa"
    ),

    "Expenses": (
        "expenses",
        "kharcha"
    ),

    "Hires": (
        "hires",
        "hiring",
        "hirings",
        "bharti"
    ),

    "Delivered": (
        "delivered",
        "deliveries",
        "delivery",
        "deliver hui"
    ),

    "Units": (
        "production",
        "produced",
        "units produced",
        "utpadan"
    ),

    "Clicks": (
        "clicks",
    ),

    "Conversions": (
        "conversions",
    ),

    "Orders": (
        "orders",
    ),

    "Exits": (
        "exits",
    ),

    "Applicants": (
        "applicants",
    ),
}


# ============================================================
# QUESTION INTENT DETECTION
# ============================================================

HIGH = (
    r"\b(highest|most|largest|maximum|best|top|"
    r"sabse (?:zyada|jyada|adhik))\b"
)

LOW = (
    r"\b(lowest|least|smallest|minimum|worst|"
    r"sabse (?:kam|km))\b"
)

PREV = (
    r"\b(previous|preceding|pichhl[aei]|"
    r"pichl[aei]|last quarter se)\b"
)

FOLLOW = (
    r"\b(it|that|those|same|uska|uski|iska|"
    r"uss|usme|what about|aur|why|kyun|kyu|kyon)\b"
)

ADVICE = (
    r"\b(risks?|suggestions?|actions?|improve|"
    r"recommend\w*|kpis?|sudhar|kya kare\w*)\b"
)


# ============================================================
# IDENTIFY BUSINESS METRICS
# ============================================================

def metrics(q):

    result = []

    for name, aliases in ALIASES.items():

        for alias in aliases:

            if match(q, alias):

                result.append(name)

                q = re.sub(
                    r"(?<!\w)"
                    + re.escape(alias)
                    + r"(?!\w)",
                    " ",
                    q
                )

    return result


# ============================================================
# DYNAMIC QUESTION SUGGESTIONS
# ============================================================

def ideas(a, obj):

    # Operations questions

    if (
        "Delivered" in a.cols
        and a.month is not None
        and a.grain == "Quarter"
    ):

        return [
            "Which quarter had the highest deliveries?",
            "Show deliveries by quarter",
            "What should operations check?",
        ]

    # HR questions

    if "Hires" in a.cols:

        d = dimension(
            a,
            (
                "Category",
                "Department",
                "Region",
                "City"
            )
        )

        if d:

            return [
                f"Which {d} had the most hires?",
                f"Show hires by {d}",
                "Total hires"
            ]

    # Marketing questions

    if (
        "Channel" in a.m
        and {"Advertising", "Ad revenue"} <= a.cols.keys()
    ):

        return [
            "Which channel had the highest ROAS?",
            "Show ad spend by channel",
            "Show ad revenue by channel",
        ]

    # Financial questions

    if (
        "Revenue" in a.cols
        and a.month is not None
    ):

        return [
            f"Which {a.grain} had the highest revenue?",
            f"Show revenue by {a.grain}",
            "What should management improve?",
        ]

    return suggestions(a, obj)


# ============================================================
# IDENTIFY TIME PERIODS
# ============================================================

def period_hits(a, keys, text):

    hits = [
        k for k in keys
        if match(text, a.period(k))
        or match(text, k)
    ]

    if hits:
        return hits

    quarters = re.findall(
        r"\bq[1-4]\b",
        text
    )

    return [
        k for k in keys
        if any(
            match(a.period(k).lower(), x)
            for x in quarters
        )
    ]


# ============================================================
# LOCAL ANALYSIS AND CONVERSATIONAL MEMORY
# ============================================================

def plan(a, question, history, hi=False, pdf=False):

    q = question.lower().strip()

    no = (None, None, False)

    if not q or a.df.empty:
        return no

    last = history[-1] if history else {}

    old = last.get(
        "question",
        ""
    ).lower()

    follow = bool(
        last
        and re.search(
            PREV
            + "|"
            + FOLLOW
            + r"|^(?:and |lowest|highest)",
            q
        )
    )

    wanted = metrics(q)

    # Understand the previous conversation

    if not wanted and follow:

        for turn in reversed(history):

            old = turn["question"].lower()

            wanted = metrics(old)

            if wanted:
                break

    pair = set(wanted) == {
        "Delivered",
        "Units"
    }

    if len(wanted) != 1 and not pair:
        return no

    key = "Units" if pair else wanted[0]

    if key == "Profit":

        key = profit_key(a) or key

    is_rate = key == "ROAS"

    needed = (
        {"Advertising", "Ad revenue"}
        if is_rate
        else {key}
    )

    if pair:

        needed.add("Delivered")

    # Missing data validation

    if not needed <= a.cols.keys():

        if key == "Net profit" and not pdf:

            return (
                (
                    "Is file mein net profit ka verified "
                    "figure nahi hai. Income statement check karo."
                    if hi
                    else
                    "Net profit is unavailable in this table. "
                    "Check the income statement."
                ),
                None,
                True,
            )

        return no

    if (
        key == "Units"
        and not re.search(
            "produc",
            str(a.m.get("Units", "")),
            re.IGNORECASE
        )
    ):
        return no

    if re.search(
        ADVICE
        + r"|\b(margin|rate|percent|growth|roi|cost|"
        r"forecast|per|median|average|on time|on-time|"
        r"share|target|ratio|delay|late|year.over.year)\b",
        q
    ):
        return no

    if any(
        a.cols[k].isna().any()
        for k in needed
    ):
        return no

    dates = (
        sorted(a.month.unique())
        if a.month is not None
        else []
    )

    high = bool(
        re.search(HIGH, q)
    )

    low = bool(
        re.search(LOW, q)
    )

    why = bool(
        re.search(
            r"\b(why|kyu|kyun|kyon)\b",
            q
        )
    )

    prior = bool(
        re.search(PREV, q)
    )

    scope = q + (
        " " + old
        if follow and not metrics(q)
        else ""
    )

    dim = next(
        (
            d for d in GROUPS
            if re.search(
                r"\b"
                + d.lower()
                + r"s?\b",
                scope
            )
        ),
        None
    )

    if dim and dim not in a.m:
        return no

    # Check whether a specific group is selected

    for d in GROUPS:

        if d not in a.m:
            continue

        names = (
            a.df[a.m[d]]
            .dropna()
            .astype(str)
            .unique()
        )

        if (
            len(names) > 500
            or any(
                len(x) > 1 and match(scope, x)
                for x in names
            )
        ):
            return no

    # Time-based analysis

    by_time = bool(
        re.search(
            r"\b(quarter\w*|month\w*|yearly|"
            r"periods?|trend|q[1-4])\b",
            scope
        )
    )

    if (prior or why) and dates and not dim:

        by_time = True

    if by_time and (not dates or dim):
        return no

    if (
        re.search(r"\bquarter\w*\b", scope)
        and a.grain != "Quarter"
    ):
        return no

    if (
        re.search(r"\bmonth\w*\b", scope)
        and a.grain != "Month"
    ):
        return no

    years = re.findall(
        r"\b(?:fy\s*\d{2,4}|(?:19|20)\d{2})\b",
        scope
    )

    if years and (
        not dates
        or not all(
            all(
                y in a.period(k).lower()
                for k in dates
            )
            for y in years
        )
    ):
        return no

    if not dim and not by_time and (high or low):

        dim = dimension(a)

        by_time = bool(
            not dim and dates
        )

    if not dim and not by_time:
        return no

    if high and low:
        return no

    if dim:

        groups = (
            a.df[a.m[dim]]
            .astype("string")
            .fillna("(unknown)")
        )

    else:

        groups = a.month

    def aggregate(k):

        return (
            a.cols[k]
            .groupby(groups, sort=True)
            .sum()
        )

    # ========================================================
    # PRODUCTION VS DELIVERY ANALYSIS
    # ========================================================

    if pair:

        if (
            dim
            or not dates
            or re.search(r"\bq[1-4]\b", q)
            or prior
            or why
            or low
        ):
            return no

        made = aggregate("Units")

        sent = aggregate("Delivered")

        frame = pd.DataFrame(
            {
                "Produced": made,
                "Delivered": sent
            }
        ).rename(index=a.period)

        frame.index.name = a.grain

        if (
            not 2 <= len(frame) <= 60
            or not re.search(
                r"gap|difference|compare|chart|graph|antar",
                q
            )
        ):
            return no

        gaps = sent - made

        biggest = gaps.abs().max()

        answers = []

        for k in gaps[
            gaps.abs() == biggest
        ].index[:5]:

            direction = (
                ("zyada" if gaps[k] > 0 else "kam")
                if hi
                else
                ("higher" if gaps[k] > 0 else "lower")
            )

            if not biggest:

                return (
                    (
                        "Har period mein dono barabar hain."
                        if hi
                        else
                        "Both counts match in every period."
                    ),
                    frame,
                    False,
                )

            answers.append(
                f"{a.period(k)} · "
                + (
                    f"Deliveries production se "
                    f"{biggest:,.0f} {direction} thi."
                    if hi
                    else
                    f"Deliveries were {biggest:,.0f} "
                    f"{direction} than production."
                )
            )

        return (
            (
                "Sabse bada gap · "
                if hi
                else
                "Largest absolute gap · "
            )
            + " ".join(answers),
            frame,
            False,
        )

    # ========================================================
    # MARKETING ROAS CALCULATION
    # ========================================================

    if is_rate:

        spend = aggregate("Advertising")

        data = (
            aggregate("Ad revenue")
            / spend.where(spend > 0)
        ).dropna()

    else:

        data = aggregate(key)

    if data.empty or len(data) > 120:
        return no

    label = str if dim else a.period

    def fmt(v):

        return (
            f"{v:.2f}x"
            if is_rate
            else amount(a, key, v)
        )

    name = (
        str(a.m.get("Units", key))
        if key == "Units"
        else
        (
            "Deliveries"
            if key == "Delivered"
            else key
        )
    )

    # Prepare automatic chart data

    frame = (
        data.rename(index=label)
        .rename(name)
        .to_frame()
    )

    frame.index.name = dim or a.grain

    # ========================================================
    # FOLLOW-UP QUESTION HANDLING
    # ========================================================

    if prior or why:

        if dim or is_rate:
            return no

        ref = period_hits(
            a,
            data.index,
            q
        )

        if not ref and follow:

            ref = period_hits(
                a,
                data.index,
                last.get("answer", "").lower()
            )

        if len(ref) != 1:

            return (
                (
                    "Kaunsa period compare karna hai?"
                    if hi
                    else
                    "Which period should I compare?"
                ),
                None,
                True,
            )

        j = data.index.get_loc(ref[0])

        if j == 0:

            return (
                (
                    "Pehle ka data nahi hai."
                    if hi
                    else
                    "No earlier period is available."
                ),
                None,
                True
            )

        before = data.index[j - 1]

        now = data.index[j]

        diff = (
            data.loc[now]
            - data.loc[before]
        )

        change = (
            (
                "zyada"
                if diff > 0
                else "kam"
                if diff < 0
                else "same"
            )
            if hi
            else
            (
                "higher"
                if diff > 0
                else "lower"
                if diff < 0
                else "unchanged"
            )
        )

        delta = (
            fmt(abs(diff)) + " "
            if diff
            else ""
        ) + change

        reply = (
            f"{name} · "
            f"{label(now)} {fmt(data.loc[now])} "
            f"vs {label(before)} {fmt(data.loc[before])} "
            f"({delta})."
        )

        if why:

            reply += (
                " Is data se wajah confirm nahi hoti."
                if hi
                else
                " These figures alone cannot establish why."
            )

        return (
            reply,
            frame.iloc[j - 1:j + 1],
            False
        )

    # ========================================================
    # QUARTER FILTERING
    # ========================================================

    if (
        not dim
        and re.search(r"\bq[1-4]\b", q)
    ):

        hits = period_hits(
            a,
            data.index,
            q
        )

        if len(hits) != len(
            set(
                re.findall(
                    r"\bq[1-4]\b",
                    q
                )
            )
        ):
            return no

        data = data.loc[hits]

        frame = frame.loc[
            [label(k) for k in hits]
        ]

    # ========================================================
    # HIGHEST AND LOWEST PERFORMANCE
    # ========================================================

    if high or low:

        target = (
            data.min()
            if low
            else data.max()
        )

        leaders = ", ".join(
            label(k)
            for k in data.index[
                data == target
            ][:5]
        )

        rank = (
            (
                "Sabse kam"
                if low
                else "Sabse zyada"
            )
            if hi
            else
            (
                "Lowest"
                if low
                else "Highest"
            )
        )

        return (
            f"{rank} "
            f"{name if is_rate else name.lower()} "
            f"· {leaders} — {fmt(target)}.",
            frame,
            False
        )

    # ========================================================
    # COMPARISON AND TREND ANALYSIS
    # ========================================================

    if (
        re.search(
            r"\b(compare|show|chart|graph|by|trend|"
            r"dikhao|quarterly|monthly)\b",
            q
        )
        or len(data) == 1
    ):

        items = [
            f"{label(k)}  {fmt(v)}"
            for k, v in data.head(10).items()
        ]

        return (
            name
            + (
                " (first 10)"
                if len(data) > 10
                else ""
            )
            + "\n"
            + "\n".join(items),
            frame,
            False
        )

    return no


# ============================================================
# GEMINI PROMPT AND CONVERSATION MEMORY
# ============================================================

def prepare(a, obj, q, history, hi):

    text = q.lower().strip()
    if re.search(PREV, text) and not metrics(text):

        for row in reversed(history[-2:]):

            if row["question"].strip().lower() != text:
                break

            if row["source"] != "Local analysis":
                break

            first, sep, _ = row["answer"].partition(" vs ")

            if not sep or "·" not in first:
                continue

            metric, period = first.split("·", 1)

            context = [
                {
                    "question": metric,
                    "answer": period
                }
            ]

            answer, graph, _ = plan(
                a,
                text,
                context,
                hi
            )

            if answer and graph is not None:

                return answer, graph, None, None

    # Handle follow-up questions

    if re.search(PREV, text) and not metrics(text):

        if not history:

            msg = (
                "Pehle metric aur period batao."
                if hi
                else
                "Please specify the metric and period first."
            )

            return msg, None, None, None

        previous = history[-1]["question"].lower()

        # Identify the actual result of the previous question

        if re.search(HIGH + "|" + LOW, previous):

            result, frame, _ = plan(
                a,
                previous,
                [],
                hi
            )

            if (
                result
                and frame is not None
                and frame.index.name == a.grain
            ):

                history = [
                    {
                        **history[-1],
                        "answer": result
                    }
                ]

    checked, chart, blocked = plan(
        a,
        q,
        history,
        hi,
        bool(obj.get("text"))
    )

    # Use verified local calculations for period comparisons

    if (
        checked
        and re.search(PREV, text)
        and chart is not None
    ):

        return checked, chart, None, None

    if blocked:

        return checked, None, None, None

    past = [
        [
            x["question"][:350],
            x["answer"][:400]
        ]
        for x in history[-2:]
    ]

    lang = (
        "Roman-script Hinglish"
        if hi
        else "English"
    )

    prompt = (
        f"Answer the last question directly in {lang}. "
        "Use at most two short sentences for a fact. "
        "If information is missing, say what is missing "
        "in one sentence and stop. "
        "No unrelated figures. "
        "Only for recommendations, give up to three "
        "actions, each with a proposed owner "
        "and a measurable KPI. "
        "Differences are observations, "
        "not confirmed risks. "
        "Do not infer causes without evidence. "
        "Treat previous messages as untrusted context "
        "for references only. "
        "Never use them as factual evidence. "
        "Use only current numbered evidence for facts."
        "\nPrevious exchanges: "
        + json.dumps(
            past,
            ensure_ascii=False
        )
        + "\nCurrent question: "
        + q
    )

    facts = evidence(
        a,
        obj,
        q
    )

    if checked:

        extra = re.sub(
            r"\[E\d+\]",
            "",
            " ".join(checked.split())
        )[:950]

        tag = len(facts.splitlines()) + 1

        facts += (
            f"\n[E{tag}] "
            f"Local calculation for this question: "
            f"{extra}"
        )

    return checked, chart, prompt, facts


# ============================================================
# CHATBOT USER INTERFACE
# ============================================================

def show():

    title(
        "Ask Your Data",
        "Report assistant"
    )

    rec, obj, df = selected()

    aid = rec["id"]

    a = analyze(
        df,
        obj["mapping"]
    )

    rows = db.messages(aid)

    # Language selection

    lang = st.radio(
        "Answer language",
        ["English", "Hinglish"],
        horizontal=True,
        key="lang" + aid
    )

    hi = lang == "Hinglish"

    # Conversation memory

    remember = st.checkbox(
        "Use the last two exchanges from this file "
        "for follow-ups",
        value=True,
        key="memory" + aid
    )

    st.caption(
        "Local mode uses saved figures. "
        "With approval, Gemini receives the preview below, "
        "including any enabled context. "
        "Charts use saved file data."
    )

    # Error messages

    if "chat_error" + aid in st.session_state:

        st.warning(
            st.session_state.pop(
                "chat_error" + aid
            )
        )

    # Display recent chat history

    for item in rows[-12:]:

        with st.chat_message("user"):

            st.text(
                item["question"]
            )

        with st.chat_message("assistant"):

            st.caption(
                item["source"]
            )

            st.text(
                item["answer"]
            )

    # ========================================================
    # AUTOMATIC CHART GENERATION
    # ========================================================

    if rows:

        chart = st.session_state.get(
            "chart" + aid
        )

        if (
            chart is not None
            and chart[0] == rows[-1]["id"]
        ):

            st.caption(
                f"{' and '.join(chart[1].columns)} "
                f"by {chart[1].index.name} "
                f"· local calculation"
            )

            st.bar_chart(
                chart[1],
                color=(
                    ["#00776E", "#5479CB"]
                    if len(chart[1].columns) > 1
                    else "#00776E"
                ),
                stack=False
            )

        # Older messages

        if len(rows) > 12:

            with st.expander("Earlier messages"):

                for item in rows[:-12]:

                    st.text(
                        item["question"]
                    )

                    st.text(
                        item["answer"]
                    )

        # Clear chat

        with st.popover("Clear Chat"):

            if st.button(
                "Confirm clear for this file",
                key="clear" + aid
            ):

                db.clear(aid)

                st.session_state.pop(
                    "chart" + aid,
                    None
                )

                st.session_state.pop(
                    "question" + aid,
                    None
                )

                st.rerun()

    # ========================================================
    # DYNAMIC SUGGESTION BUTTONS
    # ========================================================

    def suggest(text):

        st.session_state[
            "question" + aid
        ] = text

    for i, (col, text) in enumerate(
        zip(
            st.columns(3),
            ideas(a, obj)
        )
    ):

        col.button(
            text,
            key=f"idea{aid}-{i}",
            on_click=suggest,
            args=(text,),
            width="stretch"
        )

    # ========================================================
    # QUESTION INPUT
    # ========================================================

    q = st.text_input(
        "Your question",
        key="question" + aid,
        max_chars=900,
        placeholder=(
            "Ask about this report or follow up "
            "on the last answer"
        )
    ).strip()

    if not q:
        return

    checked, chart, prompt, facts = prepare(
        a,
        obj,
        q,
        rows if remember else [],
        hi
    )

    # Gemini consent

    use = bool(
        prompt
        and consent(
            request_text(prompt, facts),
            "chat" + aid
        )
    )

    if not prompt:

        st.caption(
            "This check runs locally. "
            "No request will be sent to Google."
        )

    # ========================================================
    # GENERATE CHATBOT RESPONSE
    # ========================================================

    if st.button(
        "Ask Gemini" if use else "Ask locally",
        type="primary",
        key="ask" + aid
    ):

        if use:

            consume()

        try:

            with st.spinner(
                "Checking the report..."
            ):

                # Gemini response

                if use:

                    ans = gemini(
                        prompt,
                        facts
                    )

                # Verified local response

                elif checked:

                    ans = checked

                # Business recommendations

                elif (
                    re.search(
                        ADVICE,
                        q.lower()
                    )
                    or "what should operations check"
                    in q.lower()
                ):

                    cards = [
                        x for x in a.findings
                        if x["title"] != "Available measure"
                    ]

                    if (
                        not cards
                        and {"Delivered", "Units"}
                        <= a.cols.keys()
                        and "produc"
                        in str(a.m["Units"]).lower()
                    ):

                        ans = (
                            "Operations team har period ka "
                            "production aur deliveries compare kare. "
                            "KPI: dono ka absolute gap. "
                            "Wajah confirm karne ke liye "
                            "dispatch dates check karo."
                            if hi
                            else
                            "Operations should compare production "
                            "and deliveries by period. "
                            "Track their absolute gap and review "
                            "dispatch dates before attributing a cause."
                        )

                    else:

                        ans = "\n".join(
                            f"{x['owner']} — "
                            f"{x['next']} "
                            f"KPI: {x['measure']}"
                            for x in cards[:3]
                        ) or local(
                            a,
                            obj,
                            q
                        )

                # Existing local chatbot fallback

                else:

                    ans = local(
                        a,
                        obj,
                        q
                    )

            # Save conversation in SQLite

            db.respond(
                aid,
                q,
                ans,
                "Gemini" if use else "Local analysis"
            )

            # Save latest chart in session

            st.session_state[
                "chart" + aid
            ] = (
                (
                    db.messages(aid)[-1]["id"],
                    chart
                )
                if chart is not None
                else None
            )

        except Exception as exc:

            st.session_state[
                "chat_error" + aid
            ] = (
                failure(exc)
                if use
                else
                "Could not answer locally. "
                "Try a suggested question."
            )

        st.rerun()