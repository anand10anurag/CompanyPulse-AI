import re
from datetime import date, datetime

import numpy as np
import pandas as pd


def stats(df):
    return {
        "Rows": len(df),
        "Columns": len(df.columns),
        "Missing cells": int(df.isna().sum().sum()),
        "Duplicates": int(df.duplicated().sum()),
    }


def clean_data(raw, drop=False, convert=True):
    df = raw.copy()
    info = []
    names = []
    for i, col in enumerate(df):
        label = re.sub(r"\s+", " ", str(col or "").replace("_", " ")).strip() or f"Field {i + 1}"
        base = label
        n = 1
        while label.casefold() in {k.casefold() for k in names}:
            n += 1
            label = f"{base} {n}"
        names.append(label)
    df.columns = names

    def trim(x):
        if isinstance(x, str):
            return x.strip() or None
        if isinstance(x, (datetime, date)):
            return x.isoformat()[:10]
        return x

    for c in df:
        df[c] = df[c].map(trim)
    before = stats(df)
    df = df.dropna(how="all").dropna(axis=1, how="all")
    if df.empty:
        raise ValueError("The source contains only blanks.")
    for c in df:
        vals = df[c].astype("string")
        non = vals.dropna()
        if re.search(r"(?i)(\bid$|employeeid$|customerid$|code|phone|zip|postal|pin$|year$|month$)", c):
            df[c] = vals
            continue
        if not convert:
            continue
        date_like = non.str.fullmatch(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}").all()
        if date_like or re.search(r"(?i)date", c):
            if date_like:
                dates = pd.to_datetime(vals.str.replace("/", "-"), format="%Y-%m-%d", errors="coerce")
                if dates.notna().sum() == len(non):
                    df[c] = dates.dt.strftime("%Y-%m-%d")
                    info.append(f"{c} standardised to ISO dates.")
                    continue
            info.append(f"{c} kept as supplied. Check invalid or ambiguous dates.")
            continue
        pct = non.str.endswith("%")
        if pct.any() and not pct.all():
            info.append(f"{c} mixes percentages and other values. Review before use.")
            continue
        symbols = set(non.str.extract(r"([$₹£€])", expand=False).dropna())
        if len(symbols) > 1:
            info.append(f"{c} mixes currencies and was kept as text.")
            continue
        v = (
            vals.str.replace(r"^\((.+)\)$", r"-\1", regex=True)
            .str.replace(r"^([+-]?)[₹$£€]\s*", r"\1", regex=True)
            .str.removesuffix("%")
            .str.strip()
        )
        good = v.str.fullmatch(
            r"[+-]?(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d+)?"
        ).fillna(False)
        if good.sum() == len(non) and not v.str.fullmatch(r"0\d+").fillna(False).any():
            numbers = pd.to_numeric(v.str.replace(",", "", regex=False), errors="coerce")
            if numbers.notna().sum() == len(non) and np.isfinite(numbers.dropna().astype(float)).all():
                df[c] = numbers.astype(float) / (100 if pct.all() else 1)
                if pct.all():
                    info.append(f"{c} converted from percentages to decimal fractions.")
                if symbols:
                    info.append(f"{c} uses {next(iter(symbols))}. No currency exchange applied.")
        elif good.sum() and good.sum() < len(non):
            info.append(f"{c} has mixed formats. Check {len(non) - good.sum()} non-numeric values.")
    if drop:
        df = df.drop_duplicates()
    return df.reset_index(drop=True), dict(
        before=before, after=stats(df), notes=info, deduplicate=drop, convert=convert
    )
