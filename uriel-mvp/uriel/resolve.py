"""Turn free text into canonical people and places using the case's lookup tables.

This is plain code on purpose: a name that is not in the table is never guessed.
"""
from __future__ import annotations

import re
from typing import Optional

from .models import CaseConfig


def _build_regex(table: dict[str, list[str]]) -> tuple[re.Pattern, dict[str, str]]:
    lookup: dict[str, str] = {}
    for canonical, aliases in table.items():
        for alias in {canonical, *aliases}:
            lookup[alias.lower()] = canonical
    # Longest alias first so "Rosario Reyes" wins over "Rosario".
    ordered = sorted(lookup, key=len, reverse=True)
    pattern = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(a) for a in ordered) + r")(?!\w)", re.I)
    return pattern, lookup


class Resolver:
    def __init__(self, config: CaseConfig):
        self.config = config
        self._people_re, self._people = _build_regex(config.people)
        self._places_re, self._places = _build_regex(config.places)

    def people_in(self, text: str) -> list[str]:
        """Canonical people mentioned in text, in order of first appearance."""
        seen: list[str] = []
        for m in self._people_re.finditer(text):
            canonical = self._people[m.group(0).lower()]
            if canonical not in seen:
                seen.append(canonical)
        return seen

    def first_place(self, text: str) -> Optional[str]:
        m = self._places_re.search(text)
        return self._places[m.group(0).lower()] if m else None

    def canonical_person(self, name: str) -> str:
        found = self.people_in(name)
        return found[0] if found else name.strip()
