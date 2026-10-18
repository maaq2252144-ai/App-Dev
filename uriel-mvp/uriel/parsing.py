"""Load documents (text or text-layer PDF) into pages. No OCR in the MVP."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .models import CaseConfig, Document, Page

HEADER_RE = re.compile(r"^(DOCUMENT|DECLARANT|ROLE|DATE):\s*(.+?)\s*$", re.I)
PAGE_MARK_RE = re.compile(r"^=== PAGE (\d+) ===\s*$", re.M)


def _parse_header(text: str) -> dict[str, str]:
    header: dict[str, str] = {}
    for line in text.splitlines()[:12]:
        m = HEADER_RE.match(line.strip())
        if m:
            header[m.group(1).upper()] = m.group(2)
    return header


def _split_pages_txt(text: str) -> list[Page]:
    parts = PAGE_MARK_RE.split(text)
    if len(parts) == 1:
        return [Page(1, text)]
    pages = []
    if parts[0].strip():
        pages.append(Page(1, parts[0]))
    for i in range(1, len(parts), 2):
        pages.append(Page(int(parts[i]), parts[i + 1]))
    return pages


def load_document(path: Path) -> Document:
    suffix = path.suffix.lower()
    if suffix == ".txt":
        text = path.read_text(encoding="utf-8")
        pages = _split_pages_txt(text)
    elif suffix == ".pdf":
        import pymupdf  # imported here so text-only use does not need it
        with pymupdf.open(path) as pdf:
            pages = [Page(i + 1, p.get_text()) for i, p in enumerate(pdf)]
        text = pages[0].text if pages else ""
        if not any(p.text.strip() for p in pages):
            raise ValueError(f"{path.name} has no text layer (scanned PDF). OCR is not in the MVP.")
    else:
        raise ValueError(f"Unsupported file type: {path.name}")

    header = _parse_header(pages[0].text if pages else text)
    return Document(
        doc_id=path.stem,
        title=header.get("DOCUMENT", path.stem),
        declarant=header.get("DECLARANT", "Unknown"),
        role=header.get("ROLE", ""),
        pages=pages,
    )


def load_config(path: Path) -> CaseConfig:
    data = json.loads(path.read_text(encoding="utf-8"))
    return CaseConfig(event_date=data["event_date"], people=data["people"], places=data["places"])


def load_case_dir(case_dir: Path) -> tuple[CaseConfig, list[Document]]:
    """Expects case.json plus a docs/ folder of .txt or .pdf files."""
    config = load_config(case_dir / "case.json")
    docs_dir = case_dir / "docs"
    files = sorted(p for p in docs_dir.iterdir() if p.suffix.lower() in {".txt", ".pdf"})
    return config, [load_document(p) for p in files]
