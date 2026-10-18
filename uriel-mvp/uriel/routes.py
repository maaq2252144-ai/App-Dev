"""Routes the screens call. All under /api."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from . import corroborate as corr, facts, ingest, ocr, ollama, settings, store

router = APIRouter(prefix="/api")


@router.get("/health")
def health():
    o, r = ollama.health(), ocr.available()
    return {"ok": o["ok"] and r["ok"], "ollama": o, "ocr": r}


@router.post("/documents")
async def upload(file: UploadFile = File(...)):
    name = Path(file.filename or "").name
    if Path(name).suffix.lower() not in ingest.ALLOWED:
        raise HTTPException(400, f"Allowed types: {', '.join(sorted(ingest.ALLOWED))}")
    data = await file.read()
    if len(data) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File over {settings.MAX_UPLOAD_MB} MB")
    try:
        pages = ingest.ingest(name, data)
    except Exception as err:
        raise HTTPException(422, f"Could not read file: {err}")
    doc_id = store.add_document(name, pages)
    return {"id": doc_id, "filename": name, "pages": len(pages),
            "ocr_pages": sum(p["method"] == "ocr" for p in pages),
            "chars": sum(len(p["text"]) for p in pages)}


@router.get("/documents")
def documents():
    return store.list_documents()


@router.get("/documents/{doc_id}")
def document(doc_id: int):
    d = store.get_document(doc_id)
    if d is None:
        raise HTTPException(404, "No such document")
    d["facts_result"] = store.latest_facts(doc_id)
    return d


def _need(doc_id: int) -> dict:
    d = store.get_document(doc_id)
    if d is None:
        raise HTTPException(404, f"No document {doc_id}")
    if not any(p["text"] for p in d["pages"]):
        raise HTTPException(422, f"No text could be read from {d['filename']}")
    return d


@router.post("/extract/{doc_id}")
def extract(doc_id: int):
    """One file: list its facts, each with flags."""
    try:
        doc = _need(doc_id)
        out = facts.extract_facts(doc)
        out["text_version"] = doc["text_version"]
    except ollama.LLMError as err:
        raise HTTPException(502, str(err))
    out["result_id"] = store.save_result("facts", [doc_id], out)
    return out


class CorroborateBody(BaseModel):
    doc_a: int
    doc_b: int


@router.post("/corroborate")
def corroborate(body: CorroborateBody):
    """Two files: send both to the model, return supports / contradicts links."""
    if body.doc_a == body.doc_b:
        raise HTTPException(400, "Pick two different documents")
    try:
        out = corr.corroborate(_need(body.doc_a), _need(body.doc_b))
    except ollama.LLMError as err:
        raise HTTPException(502, str(err))
    out["result_id"] = store.save_result("corroborate", [body.doc_a, body.doc_b], out)
    return out
