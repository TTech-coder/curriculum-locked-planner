"""Load the verified curriculum and look up official wording.

This module is the only place official outcome text comes from. The model never
writes it: it can only name outcome IDs, and code copies the text from here.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = REPO_ROOT / "plugin" / "data"


def data_dir() -> Path:
    return Path(os.environ.get("CURRICULUM_DATA_DIR", DEFAULT_DATA_DIR))


@dataclass(frozen=True)
class Outcome:
    id: str
    strand: str
    text: dict[str, str]


class UnknownOutcomeError(KeyError):
    """Raised when a model names an outcome ID that does not exist."""


class Curriculum:
    def __init__(self, raw: dict):
        self.name: str = raw["name"]
        self.languages: list[str] = raw["languages"]
        self._outcomes = {o["id"]: Outcome(o["id"], o["strand"], o["text"]) for o in raw["outcomes"]}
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

    def catalogue(self, language: str) -> str:
        """The ID list shown to the model so it can choose. One line per outcome."""
        return "\n".join(f"{o.id} [{o.strand}]: {o.text[language]}" for o in self.outcomes())


@lru_cache(maxsize=4)
def load_curriculum(path: str | None = None) -> Curriculum:
    p = Path(path) if path else data_dir() / "curriculum.json"
    return Curriculum(json.loads(p.read_text(encoding="utf-8")))


@lru_cache(maxsize=4)
def load_error_pairs(path: str | None = None) -> dict:
    p = Path(path) if path else data_dir() / "error_pairs.json"
    return json.loads(p.read_text(encoding="utf-8"))
