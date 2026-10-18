"""Language-model claim extractor.

The model only reads and returns JSON. Code then checks everything it said:
the quote must appear on the page, the person and place must exist in the case
tables, and the time is parsed from the quote by normalize.py. Anything that
fails a check is dropped and counted, never repaired by guessing.

Works with any OpenAI-compatible server (Ollama, vLLM, LiteLLM):
    URIEL_LLM_BASE_URL   default http://localhost:11434/v1   (Ollama)
    URIEL_LLM_MODEL      required, e.g. the model name your server exposes
    URIEL_LLM_API_KEY    optional
"""
from __future__ import annotations

import json
import os
import re
from typing import Optional

import httpx

from .extract_rules import make_claim
from .models import Claim, Document, ExtractionStats
from .normalize import parse_time_span
from .resolve import Resolver

SYSTEM_PROMPT = """You read a page from a legal document (an affidavit or report).
List every claim the author makes about where a person was or what a person did at a stated time.
Return ONLY a JSON array. Each item has exactly these keys:
  "subject": the person the claim is about, as written in the text
  "place": the place named in the claim, as written in the text
  "quote": the sentence containing the claim, copied EXACTLY from the page
Rules: copy quotes exactly, never paraphrase. Skip opinions, legal conclusions and background
with no stated time and place. If there are no claims, return [].

Example page:
"At about 8:00 in the evening of June 1, 2025, I saw Pedro Cruz at the market."
Example output:
[{"subject": "Pedro Cruz", "place": "market", "quote": "At about 8:00 in the evening of June 1, 2025, I saw Pedro Cruz at the market."}]"""


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _parse_json_array(raw: str):
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
    data = json.loads(raw)
    if not isinstance(data, list):
        raise ValueError("expected a JSON array")
    return data


def call_llm(page_text: str, client: httpx.Client, base_url: str, model: str,
             api_key: Optional[str]) -> str:
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    resp = client.post(
        f"{base_url.rstrip('/')}/chat/completions", headers=headers, timeout=120,
        json={"model": model, "temperature": 0,
              "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                           {"role": "user", "content": page_text}]},
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def extract_claims(doc: Document, resolver: Resolver, default_date: str,
                   counter_start: int = 1, client: Optional[httpx.Client] = None
                   ) -> tuple[list[Claim], ExtractionStats]:
    base_url = os.environ.get("URIEL_LLM_BASE_URL", "http://localhost:11434/v1")
    model = os.environ.get("URIEL_LLM_MODEL")
    if not model:
        raise RuntimeError("Set URIEL_LLM_MODEL to the model name your server exposes.")
    api_key = os.environ.get("URIEL_LLM_API_KEY")
    client = client or httpx.Client()

    stats = ExtractionStats()
    claims: list[Claim] = []
    n = counter_start
    for page in doc.pages:
        items = None
        for attempt in range(2):  # one retry on malformed output
            try:
                items = _parse_json_array(call_llm(page.text, client, base_url, model, api_key))
                break
            except (ValueError, KeyError, json.JSONDecodeError):
                continue
        if items is None:
            stats.dropped_bad_output += 1
            stats.notes.append(f"{doc.doc_id} page {page.number}: model output was not valid JSON")
            continue

        page_norm = _norm(page.text)
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("quote"), str):
                stats.dropped_bad_output += 1
                continue
            quote = _norm(item["quote"])
            if quote not in page_norm:            # the model invented or altered the text
                stats.dropped_quote_not_found += 1
                continue
            subject_hint = str(item.get("subject", ""))
            place_hint = str(item.get("place", ""))
            people = resolver.people_in(subject_hint) or resolver.people_in(quote)
            place = resolver.first_place(place_hint) or resolver.first_place(quote)
            span = parse_time_span(quote, default_date)
            if not (people and place and span):
                stats.dropped_missing_field += 1
                continue
            claims.append(make_claim(f"C{n}", doc, resolver, page.number, quote, people[0], place, span))
            n += 1
            stats.kept += 1
    return claims, stats
