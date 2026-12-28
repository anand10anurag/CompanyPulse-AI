import json

from . import database as db
from .data_analyzer import analyze
from .file_handler import safe_name
from .report_generator import excel_file, report


def history(aid=None):
    sql = """SELECT r.*,u.name,u.kind,u.uploaded,a.category,a.status,a.excel,a.nrows
    FROM generated_reports r JOIN analyses a ON a.id=r.analysis_id
    JOIN uploads u ON u.id=a.upload_id"""
    return db.query(
        sql + (" WHERE a.id=?" if aid else "") + " ORDER BY r.created DESC,r.rowid DESC",
        (aid,) if aid else (),
    )


def write(rel, content, track):
    target = db.path(rel)
    with target.open("xb") as f:
        track.append(target)
        f.write(content)


def create(name, raw, df, obj, aid=None, progress=lambda n: None):
    aid = aid or db.uid()
    name = safe_name(name)
    if history(aid):
        return aid
    progress(4)
    a = analyze(df, obj["mapping"])
    progress(5)
    if obj["text"] and df.empty:
        a.categories = ["Document"]
    uid = db.uid()
    rid = db.uid()
    kind = name.rsplit(".", 1)[1].lower()
    original = f"data/uploads/{uid}.{kind}"
    processed = f"data/processed/{aid}.json"
    excel = f"reports/excel/{aid}.xlsx" if not df.empty else None
    pdf = f"reports/pdf/{rid}.pdf"
    created = db.now()
    meta = dict(obj, frame=json.loads(df.to_json(orient="split", index=False, double_precision=15)))
    progress(6)
    payload = report(name, rid, 1, created, obj, a, db.settings())
    progress(7)
    track = []
    try:
        with db.session() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if conn.execute("SELECT 1 FROM analyses WHERE id=?", (aid,)).fetchone():
                return aid
            write(original, raw, track)
            write(processed, json.dumps(meta, ensure_ascii=False).encode("utf8"), track)
            conn.execute(
                "INSERT INTO uploads VALUES(?,?,?,?,?,?)",
                (uid, name, original, kind, obj.get("uploaded", created), len(raw)),
            )
            conn.execute(
                "INSERT INTO analyses VALUES(?,?,?,?,?,?,?,?,?,?)",
                (
                    aid,
                    uid,
                    created,
                    ", ".join(a.categories),
                    "Completed",
                    len(df),
                    len(df.columns),
                    processed,
                    excel,
                    1,
                ),
            )
            for section, metrics in a.sections.items():
                conn.executemany(
                    "INSERT INTO business_metrics VALUES(?,?,?,?)",
                    [(aid, section, k, v) for k, v in metrics.items()],
                )
            conn.execute(
                "INSERT INTO ai_insights VALUES(?,?,?,?,?)",
                (
                    db.uid(),
                    aid,
                    "Rules",
                    "\n".join([x["fact"] for x in a.findings] + a.actions + a.notes),
                    created,
                ),
            )
            progress(8)
            if excel:
                write(excel, excel_file(df), track)
            write(pdf, payload, track)
            conn.execute("INSERT INTO generated_reports VALUES(?,?,?,?,?)", (rid, aid, 1, created, pdf))
    except Exception:
        for file in track:
            file.unlink(missing_ok=True)
        raise
    progress(9)
    return aid


def update(aid, include=False):
    rec, obj, df = db.load(aid)
    a = analyze(df, obj["mapping"])
    opts = db.settings()
    draft = db.last_ai(aid).get("body", "") if include or opts.get("include_ai") == "yes" else ""
    rid = db.uid()
    pdf = f"reports/pdf/{rid}.pdf"
    created = db.now()
    track = []
    try:
        with db.session() as conn:
            conn.execute("BEGIN IMMEDIATE")
            version = conn.execute("SELECT last_version+1 FROM analyses WHERE id=?", (aid,)).fetchone()[
                0
            ]
            write(pdf, report(rec["name"], rid, version, created, obj, a, opts, draft), track)
            conn.execute("UPDATE analyses SET last_version=? WHERE id=?", (version, aid))
            conn.execute(
                "INSERT INTO generated_reports VALUES(?,?,?,?,?)", (rid, aid, version, created, pdf)
            )
    except Exception:
        for f in track:
            f.unlink(missing_ok=True)
        raise
    return version


def delete(rid):
    # Only the last version can delete the underlying upload and its associated chats.
    with db.session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        r = conn.execute(
            """SELECT r.pdf,a.id,a.upload_id,a.processed,a.excel,u.original FROM generated_reports r
        JOIN analyses a ON r.analysis_id=a.id JOIN uploads u ON u.id=a.upload_id WHERE r.id=?""",
            (rid,),
        ).fetchone()
        if not r:
            return
        remove = [r["pdf"]]
        conn.execute("DELETE FROM generated_reports WHERE id=?", (rid,))
        if not conn.execute(
            "SELECT 1 FROM generated_reports WHERE analysis_id=?", (r["id"],)
        ).fetchone():
            remove.extend([r["original"], r["processed"], r["excel"]])
            conn.execute("DELETE FROM uploads WHERE id=?", (r["upload_id"],))
    for rel in remove:
        if rel:
            db.path(rel).unlink(missing_ok=True)
