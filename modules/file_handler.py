"""Bounded readers. Nothing is written until the user approves analysis."""

import re
from io import BytesIO
from pathlib import PurePath
from zipfile import ZipFile

import pandas as pd
import pymupdf

LIMIT = 15_000_000


def safe_name(name):
    name = PurePath(str(name).replace("\\", "/")).name
    name = re.sub(r"[^\w. ()-]", "_", name).strip(" .")
    if (
        len(name) > 160
        or "." not in name
        or name.rsplit(".", 1)[1].lower() not in ("pdf", "csv", "xlsx")
    ):
        raise ValueError("Choose a CSV, XLSX or PDF file with a short name.")
    return name


def check(raw):
    if not raw or len(raw) > LIMIT:
        raise ValueError("Select a non-empty file up to 15 MB.")


def sheets(raw):
    check(raw)
    with ZipFile(BytesIO(raw)) as z:
        if len(z.infolist()) > 4000 or sum(i.file_size for i in z.infolist()) > 85000000:
            raise ValueError("Workbook too large after decompression.")
        if any("vbaproject" in n.lower() for n in z.namelist()):
            raise ValueError("Export the sheet without macros.")
    with pd.ExcelFile(BytesIO(raw), engine="openpyxl") as f:
        return f.sheet_names


def bounded(df):
    if df.empty or len(df) > 50000 or len(df.columns) > 120 or df.size > 1500000:
        raise ValueError("Use 1–50,000 rows, up to 120 columns and 1.5 million cells.")
    return df


def read_file(name, raw, sheet=0):
    check(raw)
    kind = safe_name(name).split(".")[-1].lower()
    if kind == "xlsx":
        sheets(raw)
        df = pd.read_excel(
            BytesIO(raw),
            sheet_name=sheet,
            engine="openpyxl",
            nrows=50001,
            dtype=object,
            keep_default_na=False,
        )
        return {"text": "", "tables": {"Worksheet": bounded(df)}, "warnings": []}
    if kind == "csv":
        if b"\0" in raw or raw.startswith((b"%PDF", b"PK\x03\x04")):
            raise ValueError("Expected a UTF-8 text CSV.")
        df = pd.read_csv(
            BytesIO(raw), encoding="utf-8-sig", nrows=50001, dtype=str, keep_default_na=False
        )
        return {"text": "", "tables": {"CSV": bounded(df)}, "warnings": []}
    if b"%PDF-" not in raw[:1024]:
        raise ValueError("Invalid PDF header.")
    pages, tables, skipped = [], {}, []
    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        if doc.needs_pass or len(doc) > 100:
            raise ValueError("Use an unlocked PDF of up to 100 pages.")
        for i, page in enumerate(doc, 1):
            text = page.get_text(sort=True).strip()
            if not text:
                skipped.append(str(i))
                continue
            pages.append(f"Page {i}\n{text}")
            try:
                found = page.find_tables()
                for j, t in enumerate(found.tables, 1):
                    grid = t.extract()
                    if len(grid) > 1 and len(grid[0]) >= 2:
                        tables[f"Page {i}, table {j}"] = bounded(pd.DataFrame(grid[1:], columns=grid[0]))
            except Exception:
                skipped.append(str(i) + " (table)")
    if not pages:
        raise ValueError("No selectable text. Apply OCR to scanned pages first.")
    text = "\n\n".join(pages)
    if len(text) > 1500000:
        raise ValueError("Split this long document into smaller PDFs.")
    return {
        "text": text,
        "tables": tables,
        "warnings": ["Skipped blank, scanned or unreadable sections on pages " + ", ".join(skipped)]
        if skipped
        else [],
    }
