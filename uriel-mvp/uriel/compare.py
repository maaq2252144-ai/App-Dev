"""Compare claims and decide whether they support or contradict each other.

All rules here are plain code, so every flag can be explained and tested.
A language-model judge can be added later for claims that need meaning-level
comparison; judge_pair() is the single place to plug it in.

Rules, for two claims about the same person from different documents:
  * places differ and the times overlap or are within TOLERANCE  -> contradicts (place)
  * places differ and the times are far apart                    -> no link (both can be true)
  * same place and times within TOLERANCE                        -> supports
  * same place, times differ by more than TOLERANCE but within
    DISCREPANCY_WINDOW                                           -> partial (time), needs review
"""
from __future__ import annotations

from datetime import datetime
from itertools import combinations

from .models import Claim, Link
from .normalize import gap_minutes

TOLERANCE_MIN = 30
DISCREPANCY_WINDOW_MIN = 120


def _span(c: Claim):
    return datetime.fromisoformat(c.start), datetime.fromisoformat(c.end)


def _fmt(c: Claim) -> str:
    s, e = _span(c)
    t = s.strftime("%I:%M %p").lstrip("0")
    return t if s == e else f"{t} to {e.strftime('%I:%M %p').lstrip('0')}"


def judge_pair(a: Claim, b: Claim):
    """Return (relation, field, gap, explanation) or None when the claims are unrelated."""
    gap = gap_minutes(_span(a), _span(b))
    who = a.subject
    if a.place != b.place:
        if gap <= TOLERANCE_MIN:
            return ("contradicts", "place", gap,
                    f"{a.declarant}'s account puts {who} at the {a.place} ({_fmt(a)}); "
                    f"{b.declarant}'s account puts {who} at the {b.place} ({_fmt(b)}).")
        return None
    if gap <= TOLERANCE_MIN:
        return ("supports", "none", gap,
                f"Both accounts place {who} at the {a.place} within {int(gap)} minutes of each other "
                f"({_fmt(a)} and {_fmt(b)}).")
    if gap <= DISCREPANCY_WINDOW_MIN:
        return ("partial", "time", gap,
                f"Both accounts place {who} at the {a.place}, but the times differ by {int(gap)} minutes "
                f"({_fmt(a)} and {_fmt(b)}). These may be separate visits; a lawyer should review.")
    return None


def compare_claims(claims: list[Claim]) -> list[Link]:
    links: list[Link] = []
    for a, b in combinations(claims, 2):
        if a.subject != b.subject or a.doc_id == b.doc_id:
            continue
        verdict = judge_pair(a, b)
        if verdict is None:
            continue
        relation, field, gap, explanation = verdict
        links.append(Link(
            link_id=f"L{len(links) + 1}", claim_a=a.claim_id, claim_b=b.claim_id,
            relation=relation, field=field, gap_minutes=round(gap, 1),
            same_declarant=(a.declarant == b.declarant), explanation=explanation,
        ))
    return links
