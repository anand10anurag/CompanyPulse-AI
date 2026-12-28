"""SQLite metadata and session-independent file storage for one local user."""

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pandas as pd

BASE = Path(os.getenv("PULSE_HOME", Path(__file__).resolve().parents[1])).resolve()


def uid():
    return str(uuid.uuid4())


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def path(rel):
    p = (BASE / rel).resolve()
    if not p.is_relative_to(BASE):
        raise ValueError("Invalid storage path.")
    return p


@contextmanager
def session():
    conn = sqlite3.connect(path("database/companypulse.db"), timeout=15)
    conn.execute("PRAGMA foreign_keys=ON")
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def setup():
    for folder in ["database", "data/uploads", "data/processed", "reports/pdf", "reports/excel"]:
        path(folder).mkdir(exist_ok=True, parents=True)
    with session() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS uploads(
        id TEXT PRIMARY KEY, name TEXT NOT NULL, original TEXT UNIQUE, kind TEXT, uploaded TEXT, size INTEGER);
        CREATE TABLE IF NOT EXISTS analyses(
        id TEXT PRIMARY KEY, upload_id TEXT UNIQUE REFERENCES uploads(id) ON DELETE CASCADE,
        created TEXT, category TEXT, status TEXT, nrows INTEGER, ncols INTEGER, processed TEXT UNIQUE,
        excel TEXT UNIQUE, last_version INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS business_metrics(
        analysis_id TEXT REFERENCES analyses(id) ON DELETE CASCADE, area TEXT, label TEXT, value REAL,
        PRIMARY KEY(analysis_id,area,label));
        CREATE TABLE IF NOT EXISTS ai_insights(
        id TEXT PRIMARY KEY, analysis_id TEXT REFERENCES analyses(id) ON DELETE CASCADE,
        source TEXT, body TEXT, created TEXT);
        CREATE TABLE IF NOT EXISTS generated_reports(
        id TEXT PRIMARY KEY, analysis_id TEXT REFERENCES analyses(id) ON DELETE CASCADE,
        version INTEGER, created TEXT, pdf TEXT UNIQUE, UNIQUE(analysis_id,version));
        CREATE TABLE IF NOT EXISTS chat_history(
        id INTEGER PRIMARY KEY, analysis_id TEXT REFERENCES analyses(id) ON DELETE CASCADE,
        question TEXT, answer TEXT, source TEXT, created TEXT);
        CREATE TABLE IF NOT EXISTS work_items(analysis_id TEXT REFERENCES analyses(id) ON DELETE CASCADE, title TEXT, owner TEXT, due TEXT, status TEXT, note TEXT, updated TEXT, PRIMARY KEY(analysis_id,title));
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);
        """)


def query(sql, args=()):
    with session() as db:
        return [dict(r) for r in db.execute(sql, args)]


def settings():
    return {x["key"]: x["value"] for x in query("SELECT * FROM settings")}


def preferences(pairs):
    with session() as db:
        db.executemany("INSERT OR REPLACE INTO settings VALUES (?,?)", pairs.items())


def load(aid):
    rows = query(
        """SELECT a.*,u.name,u.kind,u.uploaded FROM analyses a
                   JOIN uploads u ON a.upload_id=u.id WHERE a.id=?""",
        (aid,),
    )
    if not rows:
        return None
    record = rows[0]
    obj = json.loads(path(record["processed"]).read_text(encoding="utf8"))
    rec = obj.pop("frame")
    return record, obj, pd.DataFrame(rec["data"], columns=rec["columns"])


def save_insight(aid, source, text):
    with session() as db:
        db.execute("INSERT INTO ai_insights VALUES(?,?,?,?,?)", (uid(), aid, source, text, now()))


def last_ai(aid):
    return next(
        iter(
            query(
                "SELECT body,source FROM ai_insights WHERE analysis_id=? AND source!='Rules' ORDER BY rowid DESC LIMIT 1",
                (aid,),
            )
        ),
        {},
    )


def messages(aid):
    return query("SELECT * FROM chat_history WHERE analysis_id=? ORDER BY id", (aid,))


def respond(aid, q, response, source):
    with session() as db:
        db.execute(
            "INSERT INTO chat_history(analysis_id,question,answer,source,created) VALUES(?,?,?,?,?)",
            (aid, q, response, source, now()),
        )


def clear(aid):
    with session() as db:
        db.execute("DELETE FROM chat_history WHERE analysis_id=?", (aid,))


def tasks(aid):
    return query("SELECT * FROM work_items WHERE analysis_id=? ORDER BY rowid DESC", (aid,))


def save_task(aid, title, owner, due, status, note):
    with session() as conn:
        conn.execute(
            """INSERT INTO work_items VALUES(?,?,?,?,?,?,?)
        ON CONFLICT(analysis_id,title) DO UPDATE SET owner=excluded.owner, due=excluded.due,
        status=excluded.status,note=excluded.note,updated=excluded.updated""",
            (aid, title, owner, due, status, note, now()),
        )
