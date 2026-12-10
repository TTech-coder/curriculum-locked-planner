"""Compare a piece of text with the official wording, word by word.

The rule:
- Whitespace differences are ignored (line breaks, double spaces, tabs).
- Straight and curly quotes and apostrophes count as the same character.
- Unicode is normalised (NFC), so a fada typed as one character or as a letter
  plus a combining accent counts as the same letter.
- Everything else is significant: a changed, added or missing word, a missing or
  added fada, a change of case, a change of punctuation.

This module uses only the standard library. plugin/mcp/wording.py is an exact
copy so the MCP server can run without this package installed; a test keeps
the two files identical.
"""

from __future__ import annotations

import difflib
import re
import unicodedata
from dataclasses import dataclass, field

_QUOTES = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'", "ʼ": "'", "′": "'",
    "“": '"', "”": '"', "„": '"', "‟": '"', "″": '"',
})


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFC", text).translate(_QUOTES)
    return " ".join(text.split())


def _tokens(text: str) -> list[str]:
    t = normalise(text)
    return t.split(" ") if t else []


@dataclass
class WordingResult:
    matches: bool
    differences: list[dict] = field(default_factory=list)

    def summary(self) -> str:
        if self.matches:
            return "Matches the official wording."
        parts = []
        for d in self.differences:
            if d["change"] == "changed":
                parts.append(f"'{d['official']}' became '{d['given']}'")
            elif d["change"] == "missing":
                parts.append(f"'{d['official']}' is missing")
            else:
                parts.append(f"'{d['given']}' was added")
        return "Differs from the official wording: " + "; ".join(parts) + "."

    def as_dict(self) -> dict:
        return {"matches": self.matches, "differences": self.differences, "summary": self.summary()}


def compare(official: str, given: str) -> WordingResult:
    """Word-level comparison of `given` against `official`."""
    a, b = _tokens(official), _tokens(given)
    if a == b:
        return WordingResult(True)
    diffs = []
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        change = {"replace": "changed", "delete": "missing", "insert": "added"}[op]
        diffs.append({"change": change, "official": " ".join(a[i1:i2]), "given": " ".join(b[j1:j2])})
    return WordingResult(False, diffs)


# A plan line that quotes an outcome: "- **SCI.3** <wording>".
OUTCOME_LINE = re.compile(r"^\s*[-*]\s+\*\*(?P<id>[A-Za-z0-9_.\-]+)\*\*\s+(?P<text>.+?)\s*$")


def outcome_lines(markdown: str, section_marker: str | None = None) -> list[tuple[str, str]]:
    """(id, text) for every outcome line. If section_marker is given, only lines
    between that heading and the next heading are read."""
    lines = markdown.splitlines()
    if section_marker is not None:
        start = next((i for i, ln in enumerate(lines) if ln.startswith("#") and section_marker in ln), None)
        if start is None:
            return []
        end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("#")), len(lines))
        lines = lines[start + 1:end]
    out = []
    for ln in lines:
        m = OUTCOME_LINE.match(ln)
        if m:
            out.append((m.group("id"), m.group("text")))
    return out


def fold(text: str) -> str:
    """Lower case, fadas removed. Used for search only, never for checking."""
    t = unicodedata.normalize("NFD", normalise(text).casefold())
    return "".join(ch for ch in t if not unicodedata.combining(ch))
