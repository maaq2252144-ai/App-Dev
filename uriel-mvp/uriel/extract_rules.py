"""Rule-based claim extractor.

A stand-in for the language model so the pipeline runs offline and the tests are
repeatable. A claim is one sentence that names a place and a time and is about a
person from the case's alias table. extract_llm.py replaces this with a model.
"""
from __future__ import annotations

import re

from .models import Claim, Document, ExtractionStats
from .normalize import parse_time_span
from .resolve import Resolver

_ABBREV = re.compile(r"\b([apAP])\.([mM])\.|\b(Mr|Mrs|Ms|Dr|No|Atty)\.")
_FIRST_PERSON = re.compile(r"\b(I|my|me|ako)\b")
_NUMBERING = re.compile(r"^\s*\d+[.)]\s*")


def split_sentences(text: str) -> list[str]:
    """Split a page into sentences, one line at a time, keeping abbreviations like p.m. intact."""
    sentences: list[str] = []
    for line in text.splitlines():
        line = _NUMBERING.sub("", line).strip()
        if not line:
            continue
        protected = _ABBREV.sub(lambda m: m.group(0).replace(".", "․"), line)
        for part in re.split(r"(?<=[.!?])\s+", protected):
            part = part.replace("․", ".").strip()
            if part:
                sentences.append(part)
    return sentences


def make_claim(claim_id, doc, resolver, page, quote, subject, place, span) -> Claim:
    return Claim(
        claim_id=claim_id, doc_id=doc.doc_id,
        declarant=resolver.canonical_person(doc.declarant),
        page=page, quote=quote, subject=subject, place=place,
        start=span[0].isoformat(), end=span[1].isoformat(),
    )


def pick_subject(sentence: str, declarant: str, resolver: Resolver):
    """Who is the sentence about? Another named person first, else the declarant."""
    people = resolver.people_in(sentence)
    others = [p for p in people if p != declarant]
    if others:
        return others[0]
    if people or _FIRST_PERSON.search(sentence):
        return declarant
    return None


def extract_claims(doc: Document, resolver: Resolver, default_date: str,
                   counter_start: int = 1) -> tuple[list[Claim], ExtractionStats]:
    stats = ExtractionStats()
    claims: list[Claim] = []
    declarant = resolver.canonical_person(doc.declarant)
    n = counter_start
    for page in doc.pages:
        for sentence in split_sentences(page.text):
            span = parse_time_span(sentence, default_date)
            place = resolver.first_place(sentence)
            subject = pick_subject(sentence, declarant, resolver)
            if not (span and place and subject):
                continue  # sentences without a time, a place and a person are not comparable claims
            claims.append(make_claim(f"C{n}", doc, resolver, page.number, sentence, subject, place, span))
            n += 1
            stats.kept += 1
    return claims, stats
