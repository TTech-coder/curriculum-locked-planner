"""Deterministic checks. Code, not a model, so they cannot be talked out of a result.

Each check returns Flags with one of three severities:

- "gate": an integrity fault code can prove (an unknown outcome ID, a child's
  name from the notes, Irish text that is mostly English). The document never
  ships while a gate flag is present. An activity-level gate gets one repair.
- "repair": a model checker's serious finding. One repair; if it survives, the
  document still ships and the finding goes to the owner. A model's opinion
  never blocks a teacher.
- "flag": logged for the owner. Never blocks, never shown to the teacher.

The two placeholder guards (child details, bookings) are deliberately simple:
they show where such a rule sits in the pipeline, not a finished safeguarding
system.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .curriculum import Curriculum
from .schema import PlanSelection


@dataclass(frozen=True)
class Flag:
    check: str
    severity: str  # "gate" | "repair" | "flag"
    activity_index: int | None
    message: str


def _words(s: str) -> list[str]:
    return re.findall(r"[\wáéíóúÁÉÍÓÚ']+", s.lower())


def check_outcome_ids(plan: PlanSelection, curriculum: Curriculum) -> list[Flag]:
    flags = []
    seen = set()
    for i, a in enumerate(plan.activities):
        if a.outcome_id is None:  # no link is better than a wrong link
            continue
        if a.outcome_id not in curriculum.ids:
            flags.append(Flag("unknown_outcome_id", "gate", None, f"'{a.outcome_id}' is not in the curriculum"))
        if a.outcome_id in seen:
            flags.append(Flag("duplicate_outcome_id", "flag", i, f"'{a.outcome_id}' is used twice"))
        seen.add(a.outcome_id)
    if not 1 <= len(plan.activities) <= 4:
        flags.append(Flag("activity_count", "gate", None, f"{len(plan.activities)} activities; expected 1 to 4"))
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
                flags.append(Flag("restated_outcome", "flag", i,
                                  f"Activity restates the wording of {oid} ({overlap:.0%} overlap)"))
    return flags


# Heuristics, not comprehensive detection. A trip or visit in a plan is fine as a suggestion, a
# condition or a negation; it is flagged when stated as happening and the notes don't say it's arranged.
_VISIT = re.compile(
    r"\b(visit|visits|trip|trips|outing|tour|field trip|nature walk|visitor|guest)\b"
    r"|\b(cuairt|cuairteanna|turas|turais|siúlóid dúlra|cuairteoir|aoi)\b", re.IGNORECASE)
_BOOKED = re.compile(
    r"\b(booked|arranged|confirmed|organised|organized)\b"
    r"|\b(curtha in áirithe|cuireadh in áirithe|in áirithe|eagraithe|eagraíodh|socraithe|socraíodh|deimhnithe|dearbhaithe)\b",
    re.IGNORECASE)
_HEDGED = re.compile(
    r"\b(if|could|might|may|possible|possibly|perhaps|consider|would|no|not|never|isn't|aren't)\b"
    r"|\b(má|dá|d'fhéadfaí|d'fhéadfadh|b'fhéidir|níl|ní|níor|gan)\b", re.IGNORECASE)


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def check_no_invented_bookings(plan: PlanSelection, teacher_notes: str) -> list[Flag]:
    """'There's a park nearby' does not mean a visit is booked. Suggestions, conditions and
    negations pass; a trip stated as happening is flagged unless the notes say it is arranged."""
    if _BOOKED.search(teacher_notes):
        return []
    flags = []
    for i, a in enumerate(plan.activities):
        for sent in _sentences(a.text):
            if _VISIT.search(sent) and not _HEDGED.search(sent):
                flags.append(Flag("invented_booking", "flag", i,
                                  "Activity states a trip or visit the teacher did not say is arranged"))
                break
    return flags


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
            if any(re.search(rf"(?<![\w-]){re.escape(v)}\b", a.text, re.IGNORECASE) for v in _name_forms(n)):
                flags.append(Flag("child_details", "gate", i, f"A child's name from the notes ('{n}') is in the plan"))
                break
    return flags


def _name_forms(name: str) -> set[str]:
    """The name plus its common Irish mutated forms: h-prefix (le hAoife), séimhiú (a Sheáin,
    le Siobhán -> le Shiobhán), urú (ag nGearóid is rare but cheap to cover)."""
    forms = {name}
    first, rest = name[0], name[1:]
    if first.lower() in "aeiouáéíóú":
        forms |= {"h" + name, "n-" + name, "t-" + name}
    if first.lower() in "bcdfgmpst" and not rest.lower().startswith("h"):
        forms.add(first + "h" + rest)
    eclipse = {"b": "m", "c": "g", "d": "n", "f": "bh", "g": "n", "p": "b", "t": "d"}
    if first.lower() in eclipse:
        forms.add(eclipse[first.lower()] + name)
    return forms


# Words that are never Irish. "is" is left out: it is the Irish copula ("Is féidir...").
_EN_FUNCTION_WORDS = {"the", "and", "will", "with", "children", "pupils", "they", "their", "of", "to"}


def check_english_leak(plan: PlanSelection, language: str) -> list[Flag]:
    if language != "ga":
        return []
    flags = []
    for i, a in enumerate(plan.activities):
        words = _words(a.text)
        hits = [w for w in words if w in _EN_FUNCTION_WORDS]
        if len(hits) >= 3 or (words and len(hits) / len(words) > 0.25):
            flags.append(Flag("english_leak", "gate", i, f"Activity looks like English, not Irish ({', '.join(hits[:5])})"))
        elif hits:
            flags.append(Flag("english_leak", "flag", i, f"English word(s) in Irish text: {', '.join(hits)}"))
    return flags


def run_all(plan: PlanSelection, curriculum: Curriculum, language: str, teacher_notes: str) -> list[Flag]:
    return (
        check_outcome_ids(plan, curriculum)
        + check_no_restated_outcomes(plan, curriculum, language)
        + check_no_invented_bookings(plan, teacher_notes)
        + check_no_child_details(plan, teacher_notes)
        + check_english_leak(plan, language)
    )


def has_gate(flags: list[Flag]) -> bool:
    return any(f.severity == "gate" for f in flags)
