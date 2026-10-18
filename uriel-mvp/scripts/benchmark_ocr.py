"""Compare baseline and improved OCR against manually verified transcriptions.

Run: .venv/Scripts/python scripts/benchmark_ocr.py data/ocr_benchmark/manifest.json
Whitespace is normalized; letter case and punctuation still count as errors.
The included fixtures are plumbing checks, not real-world accuracy evidence.
"""
import argparse
import io
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from uriel import ingest, ocr


def distance(a, b):
    """Levenshtein edit distance, with one row of working memory."""
    if len(a) < len(b):
        a, b = b, a
    row = list(range(len(b) + 1))
    for i, left in enumerate(a, 1):
        following = [i]
        for j, right in enumerate(b, 1):
            following.append(min(following[-1] + 1, row[j] + 1, row[j - 1] + (left != right)))
        row = following
    return row[-1]


def metrics(expected, actual, critical):
    expected, actual = " ".join(expected.split()), " ".join(actual.split())
    characters = distance(expected, actual)
    words = distance(expected.split(), actual.split())
    normalized = actual.casefold()
    return {"character_errors": characters, "reference_characters": len(expected),
            "word_errors": words, "reference_words": len(expected.split()),
            "character_error_rate": characters / max(len(expected), 1),
            "word_error_rate": words / max(len(expected.split()), 1),
            "missing_critical_terms": [t for t in critical if not re.search(r"(?<!\w)" + re.escape(" ".join(t.split()).casefold()) + r"(?!\w)", normalized)]}


def baseline(path):
    import pymupdf
    import pytesseract
    from PIL import Image
    def read(data):
        with Image.open(io.BytesIO(data)) as img:
            return pytesseract.image_to_string(img.convert("L"), lang=ocr._lang(), config=ocr.configure()).strip()
    if path.suffix.lower() == '.txt':
        return path.read_text(encoding='utf-8')
    if path.suffix.lower() != '.pdf':
        return read(path.read_bytes())
    with pymupdf.open(path) as doc:
        return '\n'.join(page.get_text().strip() if len(page.get_text().strip()) >= 20 else
                         read(page.get_pixmap(dpi=200).tobytes('png')) for page in doc)


def evaluate(manifest):
    entries = json.loads(manifest.read_text(encoding='utf-8'))
    if not isinstance(entries, list) or not entries:
        raise ValueError('Manifest must be a nonempty list of input/reference pairs')
    results = []
    for entry in entries:
        source = (manifest.parent / entry['input']).resolve()
        expected = (manifest.parent / entry['reference']).read_text(encoding='utf-8')
        if not expected.strip():
            raise ValueError(f'Empty reference transcription: {entry["reference"]}')
        critical = entry.get('critical_terms', [])
        improved = '\n'.join(p['text'] for p in ingest.ingest(source.name, source.read_bytes()))
        results.append({"label": entry.get('label', source.name),
                        "baseline_200dpi": metrics(expected, baseline(source), critical),
                        "improved": metrics(expected, improved, critical)})
    totals = {}
    for mode in ('baseline_200dpi', 'improved'):
        char_errors = sum(r[mode]['character_errors'] for r in results)
        char_total = sum(r[mode]['reference_characters'] for r in results)
        word_errors = sum(r[mode]['word_errors'] for r in results)
        word_total = sum(r[mode]['reference_words'] for r in results)
        totals[mode] = {"character_error_rate": char_errors / max(char_total, 1),
                        "word_error_rate": word_errors / max(word_total, 1)}
    return {"note": "Small fixture benchmark; do not use as a product accuracy claim. Add representative English, Filipino and mixed-language pages with independently checked transcriptions.",
            "normalization": "whitespace only", "documents": results, "weighted_totals": totals}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    report = json.dumps(evaluate(args.manifest.resolve()), indent=2, ensure_ascii=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding='utf-8')
    print(report)
