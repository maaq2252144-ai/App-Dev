"""Turn an uploaded file into pages of text, remembering how each page was read."""
from __future__ import annotations

from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree

import pymupdf

from . import ocr, settings

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
ALLOWED = {".txt", ".pdf", ".docx"} | IMAGE_EXT


def ingest(filename: str, data: bytes) -> list[dict]:
    """Returns [{page, text, method}] where method is 'text', 'pdf-text' or 'ocr'."""
    ext = Path(filename).suffix.lower()
    if ext == ".txt":
        return [{"page": 1, "text": data.decode("utf-8", errors="replace").strip(), "method": "text"}]
    if ext == ".docx":
        # Read paragraphs and table cells in document order without executing Office content.
        # Word pagination depends on the renderer; this is one logical text section.
        with ZipFile(BytesIO(data)) as archive:
            part = archive.getinfo("word/document.xml")
            if part.file_size > 20 * 1024 * 1024:
                raise ValueError("Word document text exceeds the 20 MB extraction limit")
            xml = archive.read(part)
        if b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper():
            raise ValueError("Word XML declarations are not supported")
        root = ElementTree.fromstring(xml)
        ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        paragraphs = []
        for paragraph in root.iter(ns + "p"):
            text = "".join((node.text or "") if node.tag == ns + "t" else
                           "\t" if node.tag == ns + "tab" else "\n" if node.tag in (ns + "br", ns + "cr") else ""
                           for node in paragraph.iter())
            if text.strip():
                paragraphs.append(text)
        return [{"page": 1, "text": "\n".join(paragraphs), "method": "docx-text"}]
    if ext in IMAGE_EXT:
        return [{"page": 1, "method": "ocr", **ocr.analyze_image(data)}]
    if ext == ".pdf":
        pages = []
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            for i, page in enumerate(pdf, start=1):
                text = page.get_text().strip()
                if len(text) >= settings.MIN_TEXT_CHARS:
                    pages.append({"page": i, "text": text, "method": "pdf-text"})
                else:                       # scanned page: no text layer, so read it as an image
                    result = ocr.analyze_image(page.get_pixmap(dpi=settings.OCR_DPI).tobytes("png"))
                    result["ocr"]["render_dpi"] = settings.OCR_DPI
                    pages.append({"page": i, "method": "ocr", **result})
        return pages
    raise ValueError(f"Unsupported file type: {ext}")
