"""Thin client for Ollama's native API. The model only ever returns JSON; code validates it."""
from __future__ import annotations

import json

import httpx

from . import settings


class LLMError(RuntimeError):
    pass


def health() -> dict:
    try:
        r = httpx.get(f"{settings.OLLAMA_URL}/api/tags", timeout=5)
        r.raise_for_status()
    except Exception as err:
        return {"ok": False, "detail": f"cannot reach Ollama at {settings.OLLAMA_URL}: {err}"}
    names = [m["name"] for m in r.json().get("models", [])]
    want = settings.OLLAMA_MODEL
    found = any(n == want or n.split(":")[0] == want for n in names)
    return {"ok": found, "model": want, "pulled": names,
            **({} if found else {"detail": f"model not pulled. Run: ollama pull {want}"})}


def chat_json(system: str, user: str, retries: int = 1) -> dict:
    """Ask the model for a JSON object. Retries once if the reply is not valid JSON."""
    body = {
        "model": settings.OLLAMA_MODEL,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    last = ""
    for _ in range(retries + 1):
        try:
            r = httpx.post(f"{settings.OLLAMA_URL}/api/chat", json=body, timeout=settings.OLLAMA_TIMEOUT)
            r.raise_for_status()
        except Exception as err:
            raise LLMError(f"Ollama request failed: {err}")
        last = r.json().get("message", {}).get("content", "")
        try:
            out = json.loads(last)
            if isinstance(out, dict):
                return out
        except json.JSONDecodeError:
            pass
    raise LLMError(f"Model did not return valid JSON: {last[:200]!r}")
