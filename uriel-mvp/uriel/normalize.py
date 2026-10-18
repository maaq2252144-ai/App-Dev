"""Time normalization. Done in code, never by the language model."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Optional

MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"], start=1)}

DATE_RE = re.compile(
    r"\b(" + "|".join(MONTHS) + r")\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", re.I)

_PM = ("p.m.", "pm", "in the afternoon", "in the evening", "of the afternoon", "of the evening")
_AM = ("a.m.", "am", "in the morning", "of the morning")
_NIGHT = ("at night",)

TIME_RE = re.compile(
    r"(?P<h>\d{1,2})(?::(?P<m>\d{2}))?\s*"
    r"(?P<s>a\.m\.|p\.m\.|am\b|pm\b|in the morning|in the afternoon|in the evening|"
    r"at night|of the morning|of the afternoon|of the evening)?",
    re.I,
)
_SUFFIX = (r"a\.m\.|p\.m\.|am\b|pm\b|in the morning|in the afternoon|in the evening|"
           r"at night|of the morning|of the afternoon|of the evening")
RANGE_RE = re.compile(
    r"\b(?:from|between)\s+(?P<h1>\d{1,2})(?::(?P<m1>\d{2}))?\s*(?P<s1>" + _SUFFIX + r")?\s*"
    r"(?:to|until|till|and|-|–)\s*"
    r"(?P<h2>\d{1,2})(?::(?P<m2>\d{2}))?\s*(?P<s2>" + _SUFFIX + r")?",
    re.I,
)


def _to_24h(hour: int, suffix: Optional[str]) -> Optional[int]:
    s = (suffix or "").lower()
    if s in _PM:
        return hour if hour == 12 else hour + 12
    if s in _AM:
        return 0 if hour == 12 else hour
    if s in _NIGHT:
        if hour == 12:
            return 0
        return hour + 12 if 6 <= hour < 12 else hour
    return hour  # no suffix: take the number as written


def _valid_times(text: str) -> list[re.Match]:
    out = []
    for m in TIME_RE.finditer(text):
        has_minutes, has_suffix = m.group("m") is not None, m.group("s") is not None
        if not (has_minutes or has_suffix):
            continue  # a bare number such as "24 years" is not a time
        if int(m.group("h")) > 23 or int(m.group("m") or 0) > 59:
            continue
        out.append(m)
    return out


def parse_time_span(text: str, default_date: str) -> Optional[tuple[datetime, datetime]]:
    """Return (start, end) for the first time or time range found in text.

    An explicit date in the text overrides default_date. Returns None if no time is found.
    """
    day = date.fromisoformat(default_date)
    d = DATE_RE.search(text)
    if d:
        day = date(int(d.group(3)), MONTHS[d.group(1).lower()], int(d.group(2)))
        text = text[:d.start()] + " " + text[d.end():]

    def at(hour: int, minute: int, suffix: Optional[str]) -> Optional[datetime]:
        h24 = _to_24h(hour, suffix)
        if h24 is None or h24 > 23 or minute > 59:
            return None
        return datetime(day.year, day.month, day.day, h24, minute)

    # "from 7 to 10 p.m." / "between 7:00 p.m. and 10:00 p.m.": the first time may be a bare hour.
    r = RANGE_RE.search(text)
    if r and (r.group("m2") or r.group("s2")):
        s1 = r.group("s1") or (r.group("s2") if not r.group("m1") else None)
        start = at(int(r.group("h1")), int(r.group("m1") or 0), s1)
        end = at(int(r.group("h2")), int(r.group("m2") or 0), r.group("s2"))
        if start and end:
            if end < start:
                end += timedelta(days=1)
            return start, end

    matches = _valid_times(text)
    if not matches:
        return None
    m = matches[0]
    point = at(int(m.group("h")), int(m.group("m") or 0), m.group("s"))
    return (point, point) if point else None


def gap_minutes(a: tuple[datetime, datetime], b: tuple[datetime, datetime]) -> float:
    """0 if the two spans overlap, otherwise the distance between them in minutes."""
    if a[0] <= b[1] and b[0] <= a[1]:
        return 0.0
    if a[1] < b[0]:
        return (b[0] - a[1]).total_seconds() / 60
    return (a[0] - b[1]).total_seconds() / 60
