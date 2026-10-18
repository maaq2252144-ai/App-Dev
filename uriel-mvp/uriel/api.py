"""HTTP API for the MVP. Run with:  uvicorn uriel.api:app --reload

Storage is plain files under DATA_DIR/<case_id>/ (case.json, docs/, results.json),
so there is no database to set up for the MVP.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .parsing import load_case_dir
from .pipeline import analyze, assign_status
from .models import Claim, Link
from fastapi.staticfiles import StaticFiles
from . import settings
from .routes import router
from .workspace import router as workspace_router, lifespan
from .text_review import router as text_review_router

DATA_DIR = Path(os.environ.get("URIEL_DATA_DIR", "data/cases"))
CASE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
ALLOWED = {".txt", ".pdf"}

app = FastAPI(title="Uriel MVP", lifespan=lifespan)
# Open CORS is for local development only. Restrict it before any real deployment.
app.add_middleware(CORSMiddleware, allow_origins=["http://127.0.0.1:8000", "http://localhost:8000"], allow_methods=["*"], allow_headers=["*"])


def case_path(case_id: str) -> Path:
    if not CASE_ID_RE.match(case_id):
        raise HTTPException(400, "case_id may only contain letters, digits, - and _")
    return DATA_DIR / case_id


class ConfigBody(BaseModel):
    event_date: str                      # YYYY-MM-DD
    people: dict[str, list[str]]
    places: dict[str, list[str]]


class ReviewBody(BaseModel):
    decision: Literal["confirm", "dismiss"]


@app.put("/cases/{case_id}/config")
def put_config(case_id: str, body: ConfigBody):
    path = case_path(case_id)
    path.mkdir(parents=True, exist_ok=True)
    (path / "case.json").write_text(body.model_dump_json(indent=2), encoding="utf-8")
    return {"ok": True}


@app.post("/cases/{case_id}/documents")
async def upload_document(case_id: str, file: UploadFile = File(...)):
    docs_dir = case_path(case_id) / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    name = Path(file.filename or "").name            # strip any directory parts
    if Path(name).suffix.lower() not in ALLOWED:
        raise HTTPException(400, "Only .txt and text-layer .pdf files are supported")
    (docs_dir / name).write_bytes(await file.read())
    return {"saved": name}


@app.post("/cases/{case_id}/analyze")
def run_analysis(case_id: str, extractor: Literal["rules", "llm"] = "rules"):
    path = case_path(case_id)
    if not (path / "case.json").exists() or not (path / "docs").exists():
        raise HTTPException(404, "Upload a config and at least one document first")
    try:
        config, docs = load_case_dir(path)
        result = analyze(docs, config, extractor=extractor).to_dict()
    except (ValueError, RuntimeError) as err:
        raise HTTPException(422, str(err))
    result["documents"] = [{"doc_id": d.doc_id, "title": d.title, "declarant": d.declarant, "role": d.role} for d in docs]
    (path / "results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


@app.get("/cases/{case_id}/results")
def get_results(case_id: str):
    results = case_path(case_id) / "results.json"
    if not results.exists():
        raise HTTPException(404, "No results yet. Run /analyze first")
    return json.loads(results.read_text(encoding="utf-8"))


@app.post("/cases/{case_id}/links/{link_id}/review")
def review_link(case_id: str, link_id: str, body: ReviewBody):
    """The lawyer confirms or dismisses a flag. Dismissed links stop affecting claim status."""
    results_path = case_path(case_id) / "results.json"
    if not results_path.exists():
        raise HTTPException(404, "No results yet")
    data = json.loads(results_path.read_text(encoding="utf-8"))
    link = next((l for l in data["links"] if l["link_id"] == link_id), None)
    if link is None:
        raise HTTPException(404, "Unknown link")
    link["review"] = body.decision

    claim_fields = Claim.__dataclass_fields__.keys()
    claims = [Claim(**{k: c[k] for k in claim_fields}) for c in data["claims"]]
    links = [Link(**l) for l in data["links"]]
    status = assign_status(claims, links)
    for c in data["claims"]:
        c.update(status[c["claim_id"]])
    results_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


# --- connected stack: /api/* routes and the HTML screens (mounted last so /api and /docs win) ---
app.include_router(router)
app.include_router(workspace_router)
app.include_router(text_review_router)
settings.FRONTEND_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/", StaticFiles(directory=settings.FRONTEND_DIR, html=True), name="frontend")
