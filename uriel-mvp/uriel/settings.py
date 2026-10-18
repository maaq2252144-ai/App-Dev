"""All configuration in one place. Override with environment variables."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

OLLAMA_URL = os.environ.get("URIEL_OLLAMA_URL", "http://localhost:11434")
# Must match a model you have pulled, e.g. `ollama pull qwen2.5:7b`
OLLAMA_MODEL = os.environ.get("URIEL_OLLAMA_MODEL", "qwen2.5:7b")
OLLAMA_TIMEOUT = float(os.environ.get("URIEL_OLLAMA_TIMEOUT", "300"))

OCR_LANGS = os.environ.get("URIEL_OCR_LANGS", "eng+fil")   # falls back to what is installed
OCR_DPI = int(os.environ.get("URIEL_OCR_DPI", "300"))
OCR_PREPROCESS = os.environ.get("URIEL_OCR_PREPROCESS", "1") == "1"
OCR_LOW_CONFIDENCE = float(os.environ.get("URIEL_OCR_LOW_CONFIDENCE", "70"))
MIN_TEXT_CHARS = 20          # a PDF page with less text than this is treated as scanned

DATA_DIR = Path(os.environ.get("URIEL_DATA", str(ROOT / "data")))
DB_PATH = DATA_DIR / "uriel.db"
UPLOAD_DIR = DATA_DIR / "uploads"
FRONTEND_DIR = Path(os.environ.get("URIEL_FRONTEND", str(ROOT / "frontend")))
TESSERACT_CMD = os.environ.get("URIEL_TESSERACT_CMD", "")
TESSDATA_DIR = os.environ.get("URIEL_TESSDATA_DIR", str(ROOT / ".tools" / "tessdata"))
MAX_UPLOAD_MB = 20
MAX_DOC_CHARS = int(os.environ.get("URIEL_MAX_DOC_CHARS", "12000"))  # per document sent to the model
