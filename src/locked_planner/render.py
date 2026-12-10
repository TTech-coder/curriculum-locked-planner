"""Assemble the teacher's document.

Outcome wording is copied from the curriculum data here, by code. This is the
only route by which official text reaches the document.
"""

from __future__ import annotations

from .checks import Flag
from .curriculum import Curriculum
from .schema import PlanSelection

LABELS = {
    "en": {
        "title": "Science plan",
        "outcomes": "Curriculum outcomes (official wording, inserted from source)",
        "activities": "Learning experiences (AI-assisted draft)",
        "flags": "Check before use",
        "footer": "AI-assisted draft. Outcome wording is copied from the source curriculum, not generated. "
                  "Read and edit before use.",
    },
    "ga": {
        "title": "Plean eolaíochta",
        "outcomes": "Torthaí foghlama an churaclaim (an fhoclaíocht oifigiúil, curtha isteach ón bhfoinse)",
        "activities": "Eispéiris foghlama (dréacht le cúnamh AI)",
        "flags": "Seiceáil roimh úsáid",
        "footer": "Dréacht le cúnamh AI. Cóipeáladh foclaíocht na dtorthaí ón gcuraclam foinse; níor gineadh í. "
                  "Léigh agus cuir in eagar roimh úsáid.",
    },
}


def render_outcomes(outcome_ids: list[str], curriculum: Curriculum, language: str) -> str:
    """The verbatim outcomes block. Also exposed through the MCP server."""
    return "\n".join(f"- **{oid}** {curriculum.official_text(oid, language)}" for oid in outcome_ids)


def render_plan(plan: PlanSelection, curriculum: Curriculum, language: str,
                flags: list[Flag] | None = None) -> str:
    L = LABELS[language]
    ids = list(dict.fromkeys(a.outcome_id for a in plan.activities))
    parts = [
        f"# {L['title']}",
        f"## {L['outcomes']}",
        render_outcomes(ids, curriculum, language),
        f"## {L['activities']}",
        "\n".join(f"- **{a.outcome_id}** {a.text}" for a in plan.activities),
    ]
    review = [f for f in (flags or []) if f.severity == "review"]
    if review:
        parts += [f"## {L['flags']}", "\n".join(
            f"- {f.message}" + (f" (activity {f.activity_index + 1})" if f.activity_index is not None else "")
            for f in review)]
    parts.append(f"---\n_{L['footer']}_")
    return "\n\n".join(parts) + "\n"
