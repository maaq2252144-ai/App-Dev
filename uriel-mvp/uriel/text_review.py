"""Review OCR against original pages without overwriting source evidence."""
import io
import json
from pathlib import Path

import pymupdf
from fastapi import APIRouter, HTTPException, Response
from PIL import Image, ImageOps
from pydantic import BaseModel, Field

from . import ocr, settings, store

router = APIRouter(prefix="/api/workspace/evidence")


def need_document(doc_id):
    doc = store.get_document(doc_id)
    if doc is None:
        raise HTTPException(404, "Document not found")
    with store.conn() as db:
        source = db.execute("SELECT original_path FROM workspace_evidence WHERE doc_id=?", (doc_id,)).fetchone()
    if source is None:
        raise HTTPException(404, "Original evidence not available in the workspace")
    return doc, Path(source["original_path"])


def need_page(doc, number):
    page = next((p for p in doc["pages"] if p["page"] == number), None)
    if page is None:
        raise HTTPException(404, "Page not found")
    return page


def page_image(path, number):
    if not path.is_file():
        raise HTTPException(404, "Original file is missing")
    if path.suffix.lower() == ".txt":
        raise HTTPException(400, "Text files have no scanned page preview")
    if path.suffix.lower() == ".pdf":
        with pymupdf.open(path) as pdf:
            return pdf[number - 1].get_pixmap(dpi=settings.OCR_DPI).tobytes("png")
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert("RGBA")
        canvas = Image.new("RGBA", image.size, "white")
        canvas.alpha_composite(image)
        output = io.BytesIO()
        canvas.convert("RGB").save(output, format="PNG")
        return output.getvalue()


@router.get("/{doc_id}/pages/{number}/image")
def preview(doc_id: int, number: int):
    doc, path = need_document(doc_id)
    need_page(doc, number)
    return Response(page_image(path, number), media_type="image/png",
                    headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"})


class PageReview(BaseModel):
    text: str = Field(min_length=1, max_length=200000)
    base_revision: int = Field(ge=0)
    note: str = Field(min_length=1, max_length=2000)


def append_version(doc_id, number, base_revision, text, kind, note, metadata=None):
    # Revision checks and the append happen in one write transaction. Never update
    # documents.pages or originals; past comparisons retain their quoted text.
    with store.conn() as db:
        db.execute("BEGIN IMMEDIATE")
        latest = db.execute("SELECT COALESCE(MAX(id),0) FROM page_versions WHERE doc_id=? AND page=?", (doc_id, number)).fetchone()[0]
        if latest != base_revision:
            raise HTTPException(409, "This page changed in another review. Reopen it before saving.")
        db.execute("INSERT INTO page_versions(doc_id,page,kind,text,metadata,note) VALUES(?,?,?,?,?,?)",
                   (doc_id, number, kind, text, json.dumps(metadata or {}), note))
        db.execute("INSERT INTO workspace_audit(text) VALUES(?)", (f"{'Reviewed text' if kind == 'review' else 'Reprocessed OCR'}: EX-{doc_id:04d}, page {number}",))
    return store.get_document(doc_id)


@router.post("/{doc_id}/pages/{number}/review")
def save_review(doc_id: int, number: int, body: PageReview):
    doc, _ = need_document(doc_id)
    need_page(doc, number)
    if not body.text.strip() or not body.note.strip():
        raise HTTPException(422, "Reviewed text and a review note are required")
    return append_version(doc_id, number, body.base_revision, body.text, "review", body.note.strip())


class ReprocessBody(BaseModel):
    base_revision: int = Field(ge=0)


@router.post("/{doc_id}/pages/{number}/ocr")
def reprocess(doc_id: int, number: int, body: ReprocessBody):
    doc, path = need_document(doc_id)
    page = need_page(doc, number)
    if page["revision"] != body.base_revision:
        raise HTTPException(409, "Page changed. Reopen the evidence before reprocessing.")
    try:
        result = ocr.analyze_image(page_image(path, number))
    except HTTPException:
        raise
    except Exception as err:
        raise HTTPException(422, f"OCR failed: {err}")
    if not result["text"].strip():
        raise HTTPException(422, "No readable text found; existing text was kept")
    if path.suffix.lower() == ".pdf":
        result["ocr"]["render_dpi"] = settings.OCR_DPI
    return append_version(doc_id, number, body.base_revision, result["text"], "ocr",
                          "OCR rerun from the original file; human review required",
                          {"method": "ocr", "words": result["words"], "ocr": result["ocr"]})


@router.get("/{doc_id}/pages/{number}/history")
def history(doc_id: int, number: int):
    doc, _ = need_document(doc_id)
    page = need_page(doc, number)
    with store.conn() as db:
        versions = [dict(r) for r in db.execute(
            "SELECT id,kind,text,note,created FROM page_versions WHERE doc_id=? AND page=? ORDER BY id DESC", (doc_id, number))]
    return {"original_text": page["original_text"], "versions": versions}
