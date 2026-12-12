"""Load the verified curriculum and look up official wording.

This module is the only place official outcome text comes from. The model never
writes it: it can only name outcome IDs, and code copies the text from here.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .wording import WordingResult, compare, fold

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = REPO_ROOT / "plugin" / "data"


def data_dir() -> Path:
    return Path(os.environ.get("CURRICULUM_DATA_DIR", DEFAULT_DATA_DIR))


@dataclass(frozen=True)
class Outcome:
    id: str
    strand: str | dict[str, str]  # one label, or one per language
    text: dict[str, str]
    # Optional fields for real curricula: stage, element, source page per language.
    meta: dict = field(default_factory=dict, hash=False, compare=False)


    def strand_in(self, language: str) -> str:
        return self.strand[language] if isinstance(self.strand, dict) else self.strand


class UnknownOutcomeError(KeyError):
    """Raised when a model names an outcome ID that does not exist."""


class Curriculum:
    def __init__(self, raw: dict):
        self.name: str = raw["name"]
        self.languages: list[str] = raw["languages"]
        self.source: dict = raw.get("source", {})
        self.verified_against_print: bool = bool(raw.get("verified_against_print", False))
        base = {"id", "strand", "text"}
        self._outcomes = {o["id"]: Outcome(o["id"], o["strand"], o["text"],
                                           {k: v for k, v in o.items() if k not in base})
                          for o in raw["outcomes"]}
        if len(self._outcomes) != len(raw["outcomes"]):
            raise ValueError("Duplicate outcome IDs in curriculum data")
        for o in self._outcomes.values():
            missing = [lang for lang in self.languages if not o.text.get(lang)]
            if missing:
                raise ValueError(f"{o.id} has no text for {missing}")

    @property
    def ids(self) -> list[str]:
        return list(self._outcomes)

    def outcomes(self) -> list[Outcome]:
        return list(self._outcomes.values())

    def get(self, outcome_id: str) -> Outcome:
        try:
            return self._outcomes[outcome_id]
        except KeyError:
            raise UnknownOutcomeError(outcome_id) from None

    def official_text(self, outcome_id: str, language: str) -> str:
        """The exact, verified wording. Never generated, never repaired."""
        return self.get(outcome_id).text[language]

    def check_wording(self, outcome_id: str, language: str, text: str) -> WordingResult:
        """Does `text` match the official wording? See wording.py for the rule."""
        return compare(self.official_text(outcome_id, language), text)

    def search(self, keyword: str, language: str) -> list[Outcome]:
        """Outcomes whose wording or strand contains the keyword. Case and fadas are
        ignored for searching only; checking is always exact."""
        k = fold(keyword)
        return [o for o in self.outcomes() if k in fold(o.text[language]) or k in fold(o.strand_in(language))]

    def catalogue(self, language: str) -> str:
        """The ID list shown to the model so it can choose. One line per outcome."""
        return "\n".join(f"{o.id} [{o.strand_in(language)}]: {o.text[language]}" for o in self.outcomes())


@lru_cache(maxsize=4)
def load_curriculum(path: str | None = None) -> Curriculum:
    p = Path(path) if path else data_dir() / "curriculum.json"
    return Curriculum(json.loads(p.read_text(encoding="utf-8")))


@lru_cache(maxsize=4)
def load_error_pairs(path: str | None = None) -> dict:
    # The error examples belong to the method, not to a curriculum: use the curriculum folder's own
    # file if it has one, otherwise the shared one in plugin/data.
    if path:
        p = Path(path)
    else:
        p = data_dir() / "error_pairs.json"
        if not p.exists():
            p = DEFAULT_DATA_DIR / "error_pairs.json"
    return json.loads(p.read_text(encoding="utf-8"))
