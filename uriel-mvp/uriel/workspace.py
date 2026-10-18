"""Persistent local case workspace and a single-worker corroboration queue."""
from __future__ import annotations

import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from itertools import combinations
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import corroborate, ingest, settings, store

router = APIRouter(prefix="/api/workspace")
executor: ThreadPoolExecutor | None = None
SCHEMA = """
CREATE TABLE IF NOT EXISTS workspace_cases(
 id TEXT PRIMARY KEY, name TEXT NOT NULL, number TEXT, court TEXT, team TEXT,
 whiteboard TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS workspace_evidence(
 doc_id INTEGER PRIMARY KEY, case_id TEXT NOT NULL, original_path TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS workspace_removed_evidence(
 doc_id INTEGER PRIMARY KEY, case_id TEXT NOT NULL, whiteboard TEXT NOT NULL,
 removed_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS workspace_jobs(
 id TEXT PRIMARY KEY, case_id TEXT NOT NULL, doc_a INTEGER, doc_b INTEGER,
 status TEXT NOT NULL, payload TEXT, error TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS workspace_reviews(
 job_id TEXT, link_index INTEGER, decision TEXT, note TEXT NOT NULL DEFAULT '',
 PRIMARY KEY(job_id, link_index));
CREATE TABLE IF NOT EXISTS workspace_audit(
 id INTEGER PRIMARY KEY, text TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
"""


def init():
    with store.conn() as db:
        db.executescript(SCHEMA)


def audit(db, text):
    db.execute("INSERT INTO workspace_audit(text) VALUES(?)", (text,))


def active_evidence_ids(db, case_id):
    return {r[0] for r in db.execute(
        "SELECT e.doc_id FROM workspace_evidence e LEFT JOIN workspace_removed_evidence r ON r.doc_id=e.doc_id "
        "WHERE e.case_id=? AND r.doc_id IS NULL", (case_id,))}


def need_case(case_id):
    init()
    with store.conn() as db:
        row = db.execute("SELECT * FROM workspace_cases WHERE id=?", (case_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Case not found")
    return dict(row)


@asynccontextmanager
async def lifespan(app):
    global executor
    init()
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="uriel-compare")
    with store.conn() as db:
        db.execute("UPDATE workspace_jobs SET status='queued' WHERE status='processing'")
        pending = db.execute("SELECT id FROM workspace_jobs WHERE status='queued' ORDER BY created, rowid").fetchall()
    for row in pending:
        executor.submit(run_job, row["id"])
    try:
        yield
    finally:
        executor.shutdown(wait=True)
        executor = None


class NewCase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    number: str = Field(default="", max_length=100)
    court: str = Field(default="", max_length=200)
    team: list[str] = Field(default_factory=lambda: ["Local reviewer"], max_length=30)


@router.post("/cases", status_code=201)
def create_case(body: NewCase):
    if not body.name.strip():
        raise HTTPException(422, "Case name is required")
    init()
    case_id = uuid.uuid4().hex
    with store.conn() as db:
        db.execute("INSERT INTO workspace_cases(id,name,number,court,team,whiteboard) VALUES(?,?,?,?,?,?)",
                   (case_id, body.name.strip(), body.number, body.court, json.dumps(body.team),
                    json.dumps({"nodes": [], "connections": []})))
        audit(db, f"Created case {body.name.strip()}")
    return {"id": case_id}


class EditCaseName(BaseModel):
    name: str = Field(min_length=1, max_length=200)


@router.patch("/cases/{case_id}")
def edit_case_name(case_id: str, body: EditCaseName):
    name = body.name.strip()
    if not name:
        raise HTTPException(422, "Case name is required")
    init()
    with store.conn() as db:
        db.execute("BEGIN IMMEDIATE")
        case = db.execute("SELECT name FROM workspace_cases WHERE id=?", (case_id,)).fetchone()
        if not case:
            raise HTTPException(404, "Case not found")
        if case["name"] != name:
            db.execute("UPDATE workspace_cases SET name=? WHERE id=?", (name, case_id))
            audit(db, f"Renamed case {case['name']} to {name}")
    return {"id": case_id, "name": name}


@router.post("/cases/{case_id}/evidence", status_code=201)
async def upload_evidence(case_id: str, file: UploadFile = File(...)):
    need_case(case_id)
    name = Path((file.filename or "").replace("\\", "/")).name
    ext = Path(name).suffix.lower()
    if ext not in ingest.ALLOWED:
        raise HTTPException(400, "MVP supports TXT, DOCX, PDF, PNG, JPG, TIFF, BMP and WebP. Save older DOC files as DOCX first. Audio/video analysis is not available yet.")
    data = await file.read(settings.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    if len(data) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File over {settings.MAX_UPLOAD_MB} MB")
    try:
        pages = await run_in_threadpool(ingest.ingest, name, data)
    except Exception as err:
        raise HTTPException(422, f"Could not read evidence: {err}")
    if not any(p["text"].strip() for p in pages):
        raise HTTPException(422, "No text was found. Check the scan and OCR language setup.")
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    original = settings.UPLOAD_DIR / (uuid.uuid4().hex + ext)
    original.write_bytes(data)
    try:
        with store.conn() as db:
            doc_id = db.execute("INSERT INTO documents(filename,pages) VALUES(?,?)",
                                (name, json.dumps(pages))).lastrowid
            db.execute("INSERT INTO workspace_evidence VALUES(?,?,?)", (doc_id, case_id, str(original.resolve())))
            audit(db, f"Uploaded EX-{doc_id:04d}: {name}")
    except Exception:
        original.unlink(missing_ok=True)
        raise
    return {"id": doc_id, "exhibit": f"EX-{doc_id:04d}", "pages": len(pages)}


@router.delete("/cases/{case_id}/evidence/{doc_id}")
def remove_evidence(case_id: str, doc_id: int):
    case = need_case(case_id)
    exhibit = f"EX-{doc_id:04d}"
    with store.conn() as db:
        db.execute("BEGIN IMMEDIATE")
        if doc_id not in active_evidence_ids(db, case_id):
            raise HTTPException(404, "Evidence is not active in this case")
        running = db.execute("SELECT 1 FROM workspace_jobs WHERE case_id=? AND (doc_a=? OR doc_b=?) AND status='processing'",
                             (case_id, doc_id, doc_id)).fetchone()
        if running:
            raise HTTPException(409, "A comparison is running for this evidence. Wait for it to finish, then remove the evidence.")
        # Read the board inside this transaction so another client's saved edits
        # cannot be replaced by a pre-transaction snapshot.
        board = json.loads(db.execute("SELECT whiteboard FROM workspace_cases WHERE id=?", (case_id,)).fetchone()[0])
        nodes = [n for n in board["nodes"] if n.get("exhibit") == exhibit]
        node_ids = {n["id"] for n in nodes}
        edges = [edge for edge in board["connections"] if any(n in node_ids for n in edge)]
        board["nodes"] = [n for n in board["nodes"] if n["id"] not in node_ids]
        board["connections"] = [edge for edge in board["connections"] if not any(n in node_ids for n in edge)]
        db.execute("INSERT INTO workspace_removed_evidence(doc_id,case_id,whiteboard) VALUES(?,?,?)",
                   (doc_id, case_id, json.dumps({"nodes": nodes, "connections": edges})))
        cancelled = db.execute("UPDATE workspace_jobs SET status='cancelled',error='Evidence was removed from this case' "
                               "WHERE case_id=? AND (doc_a=? OR doc_b=?) AND status='queued'", (case_id, doc_id, doc_id)).rowcount
        db.execute("UPDATE workspace_cases SET whiteboard=? WHERE id=?", (json.dumps(board), case_id))
        audit(db, f"Removed {exhibit} from {case['name']}; original evidence and review history retained")
    return {"ok": True, "cancelled_comparisons": cancelled}


@router.get("/cases/{case_id}/removed-evidence")
def removed_evidence(case_id: str):
    need_case(case_id)
    with store.conn() as db:
        return [dict(r) for r in db.execute(
            "SELECT r.doc_id AS id,d.filename,r.removed_at FROM workspace_removed_evidence r "
            "JOIN documents d ON d.id=r.doc_id WHERE r.case_id=? ORDER BY r.removed_at DESC,r.doc_id DESC", (case_id,))]


@router.post("/cases/{case_id}/evidence/{doc_id}/restore")
def restore_evidence(case_id: str, doc_id: int):
    case = need_case(case_id)
    with store.conn() as db:
        db.execute("BEGIN IMMEDIATE")
        removed = db.execute("SELECT whiteboard FROM workspace_removed_evidence WHERE case_id=? AND doc_id=?", (case_id, doc_id)).fetchone()
        if removed is None:
            raise HTTPException(404, "Removed evidence not found in this case")
        board = json.loads(db.execute("SELECT whiteboard FROM workspace_cases WHERE id=?", (case_id,)).fetchone()[0])
        saved = json.loads(removed["whiteboard"])
        existing_ids = {n["id"] for n in board["nodes"]}
        remap = {}
        for node in saved["nodes"]:
            old_id = node["id"]
            node["id"] = "restored-" + uuid.uuid4().hex if old_id in existing_ids else old_id
            remap[old_id] = node["id"]
            existing_ids.add(node["id"])
            board["nodes"].append(node)
        existing_edges = {frozenset(edge) for edge in board["connections"]}
        for a, b in saved["connections"]:
            a, b = remap.get(a, a), remap.get(b, b)
            if a in existing_ids and b in existing_ids and a != b and frozenset((a, b)) not in existing_edges:
                board["connections"].append([a, b])
                existing_edges.add(frozenset((a, b)))
        # Clear only the removal marker; source files and analysis were never deleted.
        db.execute("DELETE FROM workspace_removed_evidence WHERE case_id=? AND doc_id=?", (case_id, doc_id))
        db.execute("UPDATE workspace_cases SET whiteboard=? WHERE id=?", (json.dumps(board), case_id))
        audit(db, f"Restored EX-{doc_id:04d} to {case['name']}")
    return {"ok": True}


@router.get("/evidence/{doc_id}/file")
def original_file(doc_id: int):
    init()
    with store.conn() as db:
        row = db.execute("SELECT original_path, filename FROM workspace_evidence JOIN documents ON documents.id=doc_id WHERE doc_id=?", (doc_id,)).fetchone()
    if row is None or not Path(row["original_path"]).is_file():
        raise HTTPException(404, "Original file not found")
    return FileResponse(row["original_path"], filename=row["filename"], content_disposition_type="inline",
                        headers={"X-Content-Type-Options": "nosniff"})


class CompareBody(BaseModel):
    document_ids: list[int] = Field(min_length=2, max_length=8)


@router.post("/cases/{case_id}/comparisons", status_code=202)
def queue_comparisons(case_id: str, body: CompareBody):
    need_case(case_id)
    ids = list(dict.fromkeys(body.document_ids))
    if len(ids) < 2:
        raise HTTPException(400, "Choose at least two different evidence items")
    if executor is None:
        raise HTTPException(503, "Comparison worker is not running")
    with store.conn() as db:
        db.execute("BEGIN IMMEDIATE")
        owned = active_evidence_ids(db, case_id)
        if not set(ids) <= owned:
            raise HTTPException(400, "All evidence must belong to this case")
        jobs = []
        for a, b in combinations(ids, 2):
            job_id = uuid.uuid4().hex
            db.execute("INSERT INTO workspace_jobs(id,case_id,doc_a,doc_b,status) VALUES(?,?,?,?,'queued')",
                       (job_id, case_id, a, b))
            jobs.append(job_id)
        audit(db, f"Queued {len(jobs)} evidence comparison(s)")
    for job_id in jobs:
        executor.submit(run_job, job_id)
    return {"job_ids": jobs}


def run_job(job_id):
    with store.conn() as db:
        db.execute("BEGIN IMMEDIATE")
        claimed = db.execute("UPDATE workspace_jobs SET status='processing',error=NULL WHERE id=? AND status='queued'", (job_id,)).rowcount
        if not claimed:
            return
        row = db.execute("SELECT * FROM workspace_jobs WHERE id=?", (job_id,)).fetchone()
        if not {row["doc_a"], row["doc_b"]} <= active_evidence_ids(db, row["case_id"]):
            db.execute("UPDATE workspace_jobs SET status='cancelled',error='Evidence was removed from this case' WHERE id=?", (job_id,))
            return
    try:
        a, b = store.get_document(row["doc_a"]), store.get_document(row["doc_b"])
        result = corroborate.corroborate(a, b)
        with store.conn() as db:
            db.execute("UPDATE workspace_jobs SET status='completed',payload=? WHERE id=?", (json.dumps(result), job_id))
            audit(db, f"Compared {a['filename']} and {b['filename']}: {len(result['links'])} verified relationship(s)")
    except Exception as err:
        with store.conn() as db:
            db.execute("UPDATE workspace_jobs SET status='failed',error=? WHERE id=?", (str(err), job_id))
            audit(db, f"Comparison failed: {err}")


@router.post("/jobs/{job_id}/retry", status_code=202)
def retry_job(job_id: str):
    init()
    if executor is None:
        raise HTTPException(503, "Comparison worker is not running")
    with store.conn() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM workspace_jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Comparison not found")
        if row["status"] != "failed":
            raise HTTPException(409, "Only failed comparisons can be retried")
        if not {row["doc_a"], row["doc_b"]} <= active_evidence_ids(db, row["case_id"]):
            raise HTTPException(409, "Restore removed evidence before retrying this comparison")
        db.execute("UPDATE workspace_jobs SET status='queued',error=NULL WHERE id=?", (job_id,))
    executor.submit(run_job, job_id)
    return {"id": job_id}


class ReviewBody(BaseModel):
    decision: Literal["confirm", "dismiss"] | None = None
    note: str = Field(default="", max_length=10000)


@router.post("/jobs/{job_id}/links/{index}/review")
def review(job_id: str, index: int, body: ReviewBody):
    init()
    with store.conn() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM workspace_jobs WHERE id=? AND status='completed'", (job_id,)).fetchone()
        if row is None or index < 0 or index >= len(json.loads(row["payload"])["links"]):
            raise HTTPException(404, "Finding not found")
        result = json.loads(row["payload"])
        if not {row["doc_a"], row["doc_b"]} <= active_evidence_ids(db, row["case_id"]):
            raise HTTPException(409, "Restore removed evidence before reviewing this comparison")
        if body.decision == "confirm" and any(result[key].get("text_version", 0) != store.get_document(result[key]["id"])["text_version"] for key in ("doc_a", "doc_b")):
            raise HTTPException(409, "Source text changed. Run a new comparison before confirming this finding.")
        db.execute("INSERT INTO workspace_reviews(job_id,link_index,decision,note) VALUES(?,?,?,?) "
                   "ON CONFLICT(job_id,link_index) DO UPDATE SET decision=COALESCE(excluded.decision,decision),note=excluded.note",
                   (job_id, index, body.decision, body.note))
        audit(db, f"Reviewed finding {index + 1}: {body.decision or 'note saved'}")
    return {"ok": True}


class BoardNode(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    exhibit: str = Field(default="", max_length=100)
    label: str = Field(default="", max_length=500)
    x: float = Field(allow_inf_nan=False)
    y: float = Field(allow_inf_nan=False)


class BoardBody(BaseModel):
    nodes: list[BoardNode] = Field(max_length=500)
    connections: list[tuple[str, str]] = Field(max_length=2000)


@router.put("/cases/{case_id}/whiteboard")
def save_board(case_id: str, body: BoardBody):
    need_case(case_id)
    ids = {n.id for n in body.nodes}
    if len(ids) != len(body.nodes) or any(a not in ids or b not in ids or a == b for a, b in body.connections):
        raise HTTPException(422, "Whiteboard requires unique nodes and valid connections")
    with store.conn() as db:
        db.execute("BEGIN IMMEDIATE")
        active = {f"EX-{doc_id:04d}" for doc_id in active_evidence_ids(db, case_id)}
        if any(n.exhibit and n.exhibit not in active for n in body.nodes):
            raise HTTPException(409, "Some whiteboard evidence is no longer in this case. Reload the whiteboard before saving.")
        db.execute("UPDATE workspace_cases SET whiteboard=? WHERE id=?", (body.model_dump_json(), case_id))
        audit(db, "Saved case whiteboard")
    return {"ok": True}


@router.get("")
def snapshot():
    init()
    with store.conn() as db:
        cases = [dict(r) for r in db.execute("SELECT * FROM workspace_cases ORDER BY created, rowid")]
        evidence = [dict(r) for r in db.execute("SELECT d.*,e.case_id FROM documents d JOIN workspace_evidence e ON d.id=e.doc_id "
                                              "LEFT JOIN workspace_removed_evidence r ON r.doc_id=e.doc_id WHERE r.doc_id IS NULL")]
        jobs = [dict(r) for r in db.execute("SELECT * FROM workspace_jobs ORDER BY created DESC, rowid DESC")]
        reviews = {(r["job_id"], r["link_index"]): dict(r) for r in db.execute("SELECT * FROM workspace_reviews")}
        activities = [{"time": r["created"], "text": r["text"]} for r in db.execute("SELECT * FROM workspace_audit ORDER BY id DESC LIMIT 100")]
        versions = {r["doc_id"]: r["n"] for r in db.execute("SELECT doc_id,COUNT(*) AS n FROM page_versions GROUP BY doc_id")}
    for c in cases:
        owned = {d["id"] for d in evidence if d["case_id"] == c["id"]}
        c.update(team=json.loads(c["team"]), status="Active", whiteboard=json.loads(c["whiteboard"]),
                 evidence=[], queue=[], flags=[], findings=[], summary={"contradictions": [], "corroborations": []})
        for d in evidence:
            if d["case_id"] != c["id"]:
                continue
            pages = store.get_document(d["id"])["pages"]
            c["evidence"].append({"id": d["id"], "exhibit": f"EX-{d['id']:04d}", "file": d["filename"],
                "sub": f"{len(pages)} page(s) · {sum(p['method'] == 'ocr' for p in pages)} OCR",
                "format": "Multimedia" if Path(d["filename"]).suffix.lower() in ingest.IMAGE_EXT else "Document",
                "icon": "▤", "status": "processed", "date": d["created"], "ocr": any(p["method"] == "ocr" for p in pages),
                "reviewed_pages": sum(p.get("reviewed", False) for p in pages),
                "needs_text_review": any(p["method"] == "ocr" and not p.get("reviewed") for p in pages)})
        for j in jobs:
            if j["case_id"] != c["id"] or not {j["doc_a"], j["doc_b"]} <= owned:
                continue
            tags = [f"EX-{j['doc_a']:04d}", f"EX-{j['doc_b']:04d}"]
            result = json.loads(j["payload"]) if j["payload"] else {}
            links = result.get("links", [])
            stale = bool(result) and any(result[key].get("text_version", 0) != versions.get(result[key]["id"], 0) for key in ("doc_a", "doc_b"))
            c["queue"].append({"id": j["id"], "tags": tags, "status": j["status"],
                "label": j["status"].capitalize(), "note": j["error"] or (
                    f"{len(links)} verified relationship(s); {result.get('dropped_unverified', 0)} unverified quote pair(s) discarded."
                    if j["status"] == "completed" else "Waiting for the local model"),
                "truncated": result.get("truncated", False), "stale": stale})
            for i, link in enumerate(links):
                r = reviews.get((j["id"], i), {})
                kind = {"supports": "corroboration", "contradicts": "contradiction"}.get(link["relation"], "unclear")
                finding = {"job_id": j["id"], "index": i, "type": kind, "text": link["explanation"],
                           "tags": tags, "a": link["a"], "b": link["b"], "confidence": link.get("confidence"), "note": r.get("note", ""), "review": r.get("decision"), "stale": stale}
                c["findings"].append(finding)
                if finding["review"] is None and not stale:
                    c["flags"].append(finding)
                if finding["review"] == "confirm" and kind != "unclear" and not stale:
                    bucket = "corroborations" if kind == "corroboration" else "contradictions"
                    c["summary"][bucket].append(f"{finding['text']} ({tags[0]}, p. {link['a']['page']}; {tags[1]}, p. {link['b']['page']})" +
                                                (f" — Note: {finding['note']}" if finding["note"] else ""))
    return {"cases": cases, "audit": activities}


@router.get("/cases/{case_id}/summary", response_class=PlainTextResponse)
def export_summary(case_id: str):
    need_case(case_id)
    c = next(c for c in snapshot()["cases"] if c["id"] == case_id)
    lines = [f"# {c['name']}", f"{c['number']} · {c['court']}", "Working draft — lawyer review required.", ""]
    if any(f["stale"] for f in c["findings"]):
        lines.append("Findings from earlier source-text revisions are excluded. Rerun those comparisons before relying on them.")
    for heading, bucket in (("Confirmed contradictions", "contradictions"), ("Confirmed corroborations", "corroborations")):
        lines.extend([f"## {heading}", *[f"- {t}" for t in c["summary"][bucket]], ""])
    lines.append("## Source quotations and reviewer notes")
    for f in c["findings"]:
        if f["review"] == "confirm" and not f["stale"]:
            lines.extend([f"### {f['type']}: {f['text']}", f"{f['tags'][0]}, p. {f['a']['page']}: {f['a']['quote']}",
                          f"{f['tags'][1]}, p. {f['b']['page']}: {f['b']['quote']}", f"Reviewer note: {f['note']}", ""])
    return PlainTextResponse("\n".join(lines), headers={"Content-Disposition": 'attachment; filename="findings.md"'})
