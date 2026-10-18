import re


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def quote_in(quote: str, text: str) -> bool:
    """True if the quote appears in the text (ignoring case and whitespace). The model may not invent quotes."""
    return bool(quote) and norm(quote) in norm(text)


def full_text(doc: dict, limit: int) -> str:
    parts = [f"[page {p['page']}]\n{p['text']}" for p in doc["pages"]]
    return "\n\n".join(parts)[:limit]


def page_of(quote: str, doc: dict) -> int | None:
    for p in doc["pages"]:
        if quote_in(quote, p["text"]):
            return p["page"]
    return None


def source_passages(doc: dict, prefix: str, limit: int) -> tuple[str, dict, bool]:
    """Give the model references instead of asking it to retype noisy OCR.

    Each passage is a literal substring of one page. Even an input-limit cut keeps
    its original source text and page; IDs from another document are never valid.
    """
    blocks, references, used = [], {}, 0
    for page in doc["pages"]:
        for paragraph in re.split(r"\n\s*\n", page["text"]):
            paragraph = paragraph.strip()
            for start in range(0, len(paragraph), 1500):
                passage = paragraph[start:start + 1500]
                ref = f"{prefix}{len(references) + 1}"
                header = f"[{ref}, page {page['page']}]\n"
                room = limit - used - len(header) - 2
                if room <= 0:
                    return "\n\n".join(blocks), references, True
                text = passage[:room]
                if not text.strip():
                    return "\n\n".join(blocks), references, True
                references[ref] = {"quote": text, "page": page["page"]}
                blocks.append(header + text)
                used += len(header) + len(text) + 2
                if len(text) < len(passage):
                    return "\n\n".join(blocks), references, True
    return "\n\n".join(blocks), references, False
