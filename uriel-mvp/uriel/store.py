"""SQLite storage. One table for documents; results are stored as JSON."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager

from . import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents(
  id INTEGER PRIMARY KEY AUTOINCREMENT, filename TEXT, pages TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS results(
  id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, doc_ids TEXT, payload TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS page_versions(
 id INTEGER PRIMARY KEY AUTOINCREMENT, doc_id INTEGER NOT NULL, page INTEGER NOT NULL,
 kind TEXT NOT NULL, text TEXT NOT NULL, metadata TEXT NOT NULL DEFAULT '{}',
 note TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS page_versions_document ON page_versions(doc_id,id);
"""


@contextmanager
def conn():
    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(settings.DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    try:
        yield c
        c.commit()
    finally:
        c.close()


def add_document(filename: str, pages: list[dict]) -> int:
    with conn() as c:
        return c.execute("INSERT INTO documents(filename,pages) VALUES(?,?)", (filename, json.dumps(pages))).lastrowid


def get_document(doc_id: int) -> dict | None:
    with conn() as c:
        row = c.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
        versions = [dict(r) for r in c.execute("SELECT * FROM page_versions WHERE doc_id=? ORDER BY id", (doc_id,))]
    if row is None:
        return None
    pages = json.loads(row["pages"])
    for page in pages:
        page.update(original_text=page["text"], ocr_text=page["text"], reviewed=False, revision=0)
        for version in versions:
            if version["page"] != page["page"]:
                continue
            page.update(text=version["text"], reviewed=version["kind"] == "review", revision=version["id"])
            if version["kind"] == "ocr":
                page.update(json.loads(version["metadata"]))
                page["ocr_text"] = version["text"]
    return {"id": row["id"], "filename": row["filename"], "pages": pages,
            "text_version": len(versions)}


def list_documents() -> list[dict]:
    with conn() as c:
        rows = c.execute("SELECT id, filename, pages, created FROM documents ORDER BY id DESC").fetchall()
    return [{"id": r["id"], "filename": r["filename"], "created": r["created"],
             "pages": len(json.loads(r["pages"]))} for r in rows]


def save_result(kind: str, doc_ids: list[int], payload: dict) -> int:
    with conn() as c:
        return c.execute("INSERT INTO results(kind,doc_ids,payload) VALUES(?,?,?)",
                         (kind, json.dumps(doc_ids), json.dumps(payload))).lastrowid


def latest_facts(doc_id: int) -> dict | None:
    with conn() as c:
        row = c.execute("SELECT payload FROM results WHERE kind='facts' AND doc_ids=? ORDER BY id DESC LIMIT 1",
                        (json.dumps([doc_id]),)).fetchone()
    if not row:
        return None
    result = json.loads(row["payload"])
    result["stale"] = result.get("text_version", 0) != get_document(doc_id)["text_version"]
    return result
