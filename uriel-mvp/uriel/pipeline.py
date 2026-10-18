"""Run the whole engine: extract claims, compare them, assign a status to each claim."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional

import httpx

from . import extract_llm, extract_rules
from .compare import compare_claims
from .models import CaseConfig, Claim, Document, ExtractionStats, Link
from .resolve import Resolver


@dataclass
class Analysis:
    claims: list[Claim]
    links: list[Link]
    status: dict[str, dict]          # claim_id -> {status, supported_by, contradicted_by, sources}
    stats: dict[str, ExtractionStats] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "claims": [{**asdict(c), **self.status[c.claim_id]} for c in self.claims],
            "links": [asdict(l) for l in self.links],
            "extraction": {k: asdict(v) for k, v in self.stats.items()},
        }


def assign_status(claims: list[Claim], links: list[Link]) -> dict[str, dict]:
    """contested: any contradiction. corroborated: two or more independent sources
    (different declarants). uncorroborated: only one source."""
    by_id = {c.claim_id: c for c in claims}
    status = {c.claim_id: {"supported_by": [], "contradicted_by": [], "review_needed": []} for c in claims}
    for l in links:
        a, b = by_id[l.claim_a], by_id[l.claim_b]
        bucket = {"supports": "supported_by", "contradicts": "contradicted_by", "partial": "review_needed"}[l.relation]
        if l.review == "dismiss":
            continue
        status[a.claim_id][bucket].append(b.claim_id)
        status[b.claim_id][bucket].append(a.claim_id)
    for c in claims:
        s = status[c.claim_id]
        independent = {c.declarant} | {by_id[x].declarant for x in s["supported_by"]}
        s["sources"] = len(independent)
        if s["contradicted_by"]:
            s["status"] = "contested"
        elif s["sources"] >= 2:
            s["status"] = "corroborated"
        else:
            s["status"] = "uncorroborated"
    return status


def analyze(docs: list[Document], config: CaseConfig, extractor: str = "rules",
            llm_client: Optional[httpx.Client] = None) -> Analysis:
    resolver = Resolver(config)
    claims: list[Claim] = []
    stats: dict[str, ExtractionStats] = {}
    for doc in docs:
        start = len(claims) + 1
        if extractor == "llm":
            new, st = extract_llm.extract_claims(doc, resolver, config.event_date, start, client=llm_client)
        elif extractor == "rules":
            new, st = extract_rules.extract_claims(doc, resolver, config.event_date, start)
        else:
            raise ValueError("extractor must be 'rules' or 'llm'")
        claims.extend(new)
        stats[doc.doc_id] = st
    links = compare_claims(claims)
    return Analysis(claims, links, assign_status(claims, links), stats)
