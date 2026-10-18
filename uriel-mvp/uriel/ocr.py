"""OCR wrapper (Tesseract). Swap this file's two functions to change engine."""
from __future__ import annotations

import io
import shutil
import os
from pathlib import Path

from . import settings


def configure() -> str:
    import pytesseract
    candidates = [settings.TESSERACT_CMD, shutil.which("tesseract"),
                  str(Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Tesseract-OCR/tesseract.exe"),
                  str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Tesseract-OCR/tesseract.exe")]
    binary = next((p for p in candidates if p and Path(p).is_file()), None)
    if not binary:
        raise RuntimeError("Tesseract not installed. Run scripts/setup-ocr.ps1 or set URIEL_TESSERACT_CMD.")
    pytesseract.pytesseract.tesseract_cmd = binary
    # pytesseract's Windows config parser preserves quotes in paths containing spaces.
    # Tesseract reads this subprocess environment variable without shell parsing.
    if Path(settings.TESSDATA_DIR).is_dir():
        os.environ["TESSDATA_PREFIX"] = str(Path(settings.TESSDATA_DIR).resolve())
    return ""


def available() -> dict:
    try:
        import pytesseract
        configure()
        langs = installed_langs()
        missing = [l for l in settings.OCR_LANGS.split("+") if l not in langs]
        return {"ok": not missing, "langs": langs, "using": _lang(), "missing": missing}
    except Exception as err:
        return {"ok": False, "detail": str(err)}


def installed_langs() -> list[str]:
    import pytesseract
    return [l for l in pytesseract.get_languages(config=configure()) if l != "osd"]


def _lang() -> str:
    have = set(installed_langs())
    wanted = [l for l in settings.OCR_LANGS.split("+") if l in have]
    return "+".join(wanted) or "eng"


def prepare_image(data: bytes, preprocess: bool = True):
    """Flatten transparency, honor orientation and gently deskew printed text.

    Keep the original upload untouched. Avoid aggressive thresholding/denoising,
    which can erase punctuation and faint strokes on evidence documents.
    """
    from PIL import Image, ImageOps, ImageStat
    with Image.open(io.BytesIO(data)) as source:
        rgba = ImageOps.exif_transpose(source).convert("RGBA")
        white = Image.new("RGBA", rgba.size, "white")
        white.alpha_composite(rgba)
        image = white.convert("L")
    angle = 0.0
    if preprocess:
        image = ImageOps.autocontrast(image)
        thumb = image.copy()
        thumb.thumbnail((800, 800))
        # Horizontal text lines yield stronger row-to-row ink changes when level.
        ink = thumb.point(lambda p: 255 if p < 160 else 0)

        def score(candidate):
            rows = [ImageStat.Stat(candidate.crop((0, y, candidate.width, y + 1))).sum[0]
                    for y in range(candidate.height)]
            return sum((b - a) ** 2 for a, b in zip(rows, rows[1:]))

        base = score(ink)
        best = base
        for half_degree in range(-10, 11):
            if not half_degree:
                continue
            candidate_angle = half_degree / 2
            candidate = ink.rotate(candidate_angle, resample=Image.Resampling.NEAREST, expand=False, fillcolor=0)
            value = score(candidate)
            if value > best:
                best, angle = value, candidate_angle
        if angle and best > base * 1.10:
            image = image.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=255)
        else:
            angle = 0.0
    return image, {"preprocessed": preprocess, "deskew_degrees": angle}


def analyze_image(data: bytes, preprocess: bool | None = None) -> dict:
    import pytesseract
    image, metadata = prepare_image(data, settings.OCR_PREPROCESS if preprocess is None else preprocess)
    raw = pytesseract.image_to_data(image, lang=_lang(), config=configure(), output_type=pytesseract.Output.DICT)
    words, lines, previous, current = [], [], None, []
    for i, word in enumerate(raw["text"]):
        if not word.strip():
            continue
        key = tuple(raw[k][i] for k in ("block_num", "par_num", "line_num"))
        if previous is not None and key != previous:
            lines.append(" ".join(current))
            if key[:2] != previous[:2]:
                lines.append("")
            current = []
        confidence = float(raw["conf"][i])
        words.append({"text": word, "confidence": confidence,
                      "uncertain": confidence < settings.OCR_LOW_CONFIDENCE,
                      "line": list(key), "box": [int(raw[k][i]) for k in ("left", "top", "width", "height")]})
        current.append(word)
        previous = key
    if current:
        lines.append(" ".join(current))
    return {"text": "\n".join(lines).strip(), "words": words,
            "ocr": {**metadata, "languages": _lang(), "width": image.width, "height": image.height,
                    "low_confidence_threshold": settings.OCR_LOW_CONFIDENCE,
                    "uncertain_words": sum(w["uncertain"] for w in words)}}


def ocr_image_bytes(data: bytes) -> str:
    return analyze_image(data)["text"]


def ocr_pdf_page(page) -> str:
    """page is a pymupdf Page. Render it to an image, then OCR the image."""
    pix = page.get_pixmap(dpi=settings.OCR_DPI)
    return ocr_image_bytes(pix.tobytes("png"))
