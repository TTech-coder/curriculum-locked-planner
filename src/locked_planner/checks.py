"""Deterministic checks. Code, not a model, so they cannot be talked out of a result.

Each check returns Flags. A "halt" flag stops delivery; a "review" flag is shown
to the teacher. The two placeholder guards (child details, bookings) are
deliberately simple: they show where such a rule sits in the pipeline, not a
finished safeguarding system.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .curriculum import Curriculum
from .schema import PlanSelection


@dataclass(frozen=True)
class Flag:
    check: str
    severity: str  # "halt" | "review"
    activity_index: int | None
    message: str


def _words(s: str) -> list[str]:
    return re.findall(r"[\wáéíóúÁÉÍÓÚ']+", s.lower())


def check_outcome_ids(plan: PlanSelection, curriculum: Curriculum) -> list[Flag]:
    flags = []
    seen = set()
    for i, a in enumerate(plan.activities):
        if a.outcome_id not in curriculum.ids:
            flags.append(Flag("unknown_outcome_id", "halt", i, f"'{a.outcome_id}' is not in the curriculum"))
        if a.outcome_id in seen:
            flags.append(Flag("duplicate_outcome_id", "review", i, f"'{a.outcome_id}' is used twice"))
        seen.add(a.outcome_id)
    if not 1 <= len(plan.activities) <= 6:
        flags.append(Flag("activity_count", "halt", None, f"{len(plan.activities)} activities; expected 2 to 4"))
    return flags


def check_no_restated_outcomes(plan: PlanSelection, curriculum: Curriculum, language: str,
                               threshold: float = 0.8) -> list[Flag]:
    """Flag activity text that restates official wording.

    Official text is inserted by code. If the model copies or paraphrases it into
    the free text, readers can't tell which wording is official.
    """
    flags = []
    for i, a in enumerate(plan.activities):
        act = set(_words(a.text))
        for oid in curriculum.ids:
            official = _words(curriculum.official_text(oid, language))
            if len(official) < 4:
                continue
            overlap = sum(1 for w in official if w in act) / len(official)
            if overlap >= threshold:
                flags.append(Flag("restated_outcome", "review", i,
                                  f"Activity restates the wording of {oid} ({overlap:.0%} overlap)"))
    return flags


_VISIT = re.compile(
    r"\b(visit|trip|outing|we will go|tour)\b|\b(cuairt|turas|rachaidh)\b", re.IGNORECASE)
_BOOKED = re.compile(
    r"\b(booked|arranged|confirmed|organised|organized)\b|\b(curtha in áirithe|eagraithe|socraithe)\b",
    re.IGNORECASE)


def check_no_invented_bookings(plan: PlanSelection, teacher_notes: str) -> list[Flag]:
    """'There's a park nearby' does not mean a visit is booked."""
    if _BOOKED.search(teacher_notes):
        return []
    return [Flag("invented_booking", "review", i,
                 "Activity assumes a trip or visit the teacher did not say is arranged")
            for i, a in enumerate(plan.activities) if _VISIT.search(a.text)]


_NAMED_CHILD = re.compile(
    r"\b([A-ZÁÉÍÓÚ][a-záéíóú]+)\s+(?:is|has|finds|struggles|needs|can't|cannot|won't|gets|"
    r"tá|bíonn|níl)\b")
# Irish is verb-first: "Tá Aoife cúthail".
_NAMED_CHILD_GA = re.compile(r"\b(?:Tá|tá|Bíonn|bíonn|Níl|níl)\s+([A-ZÁÉÍÓÚ][a-záéíóú]+)\b")
_NOT_NAMES = {"She", "He", "It", "This", "That", "There", "Everyone", "Nobody", "Class", "Rang", "Sé", "Sí"}


def check_no_child_details(plan: PlanSelection, teacher_notes: str) -> list[Flag]:
    """Placeholder: a name the teacher mentioned must not appear in the plan.

    Real deployments should tell teachers not to enter names at all (TeachersTech
    forms do). This catches the case where one slips through.
    """
    names = {m.group(1) for rx in (_NAMED_CHILD, _NAMED_CHILD_GA) for m in rx.finditer(teacher_notes)} - _NOT_NAMES
    flags = []
    for i, a in enumerate(plan.activities):
        for n in names:
            if re.search(rf"\b{re.escape(n)}\b", a.text):
                flags.append(Flag("child_details", "halt", i, f"A child's name from the notes ('{n}') is in the plan"))
    return flags


_EN_FUNCTION_WORDS = {"the", "and", "will", "with", "children", "pupils", "they", "their", "of", "to", "is"}


def check_english_leak(plan: PlanSelection, language: str) -> list[Flag]:
    if language != "ga":
        return []
    flags = []
    for i, a in enumerate(plan.activities):
        words = _words(a.text)
        hits = [w for w in words if w in _EN_FUNCTION_WORDS]
        if len(hits) >= 3 or (words and len(hits) / len(words) > 0.25):
            flags.append(Flag("english_leak", "halt", i, f"Activity looks like English, not Irish ({', '.join(hits[:5])})"))
        elif hits:
            flags.append(Flag("english_leak", "review", i, f"English word(s) in Irish text: {', '.join(hits)}"))
    return flags


def run_all(plan: PlanSelection, curriculum: Curriculum, language: str, teacher_notes: str) -> list[Flag]:
    return (
        check_outcome_ids(plan, curriculum)
        + check_no_restated_outcomes(plan, curriculum, language)
        + check_no_invented_bookings(plan, teacher_notes)
        + check_no_child_details(plan, teacher_notes)
        + check_english_leak(plan, language)
    )


def has_halt(flags: list[Flag]) -> bool:
    return any(f.severity == "halt" for f in flags)
