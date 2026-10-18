"""Plain data classes shared by every stage of the pipeline."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Page:
    number: int
    text: str


@dataclass
class Document:
    doc_id: str          # file name without extension
    title: str
    declarant: str       # who signed / wrote it, as written in the header
    role: str
    pages: list[Page]


@dataclass
class CaseConfig:
    """The per-case lookup tables a lawyer (or you) fills in.

    people: canonical name -> list of aliases ("the accused", "Mario", ...)
    places: canonical place -> list of keywords that mean that place
    event_date: default date (YYYY-MM-DD) for sentences that state only a time
    """
    event_date: str
    people: dict[str, list[str]]
    places: dict[str, list[str]]


@dataclass
class Claim:
    claim_id: str
    doc_id: str
    declarant: str       # canonical person who made the statement
    page: int
    quote: str           # exact text, verified to exist on the page
    subject: str         # canonical person the claim is about
    place: str           # canonical place
    start: str           # ISO datetime
    end: str             # ISO datetime (same as start for a point in time)


@dataclass
class Link:
    link_id: str
    claim_a: str
    claim_b: str
    relation: str        # supports | contradicts | partial
    field: str           # place | time | none
    gap_minutes: float
    same_declarant: bool
    explanation: str
    review: Optional[str] = None   # confirm | dismiss, set by the lawyer


@dataclass
class ExtractionStats:
    kept: int = 0
    dropped_quote_not_found: int = 0
    dropped_missing_field: int = 0
    dropped_bad_output: int = 0
    notes: list[str] = field(default_factory=list)
