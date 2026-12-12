"""Assemble the teacher's document.

Outcome wording is copied from the curriculum data here, by code. This is the
only route by which official text reaches the document. verify_document then
re-reads the finished document with the same wording check the MCP server and
the eval use, so the guarantee is checked, not assumed.

Flags are not printed. They go to the owner (Result.flags), not the teacher.
"""

from __future__ import annotations

from .curriculum import Curriculum
from .schema import PlanSelection
from .wording import outcome_lines

# Irish strings approved by Ciarán after an AI-assisted review (12 Dec 2026); not yet checked by a
# fluent teacher independently.
LABELS = {
    "en": {
        "title": "Science plan",
        "outcomes": "Curriculum outcomes (official wording, inserted from source)",
        "no_outcomes": "No outcome in this curriculum fits these notes, so none is quoted.",
        "activities": "Learning experiences (AI-assisted draft)",
        "no_link": "(no curriculum link)",
        "footer": "AI-assisted draft. Outcome wording is copied from the source curriculum, not generated. "
                  "Read and edit before use.",
    },
    "ga": {
        "title": "Plean eolaíochta",
        "outcomes": "Torthaí foghlama an churaclaim (an fhoclaíocht oifigiúil, curtha isteach ón bhfoinse)",
        "no_outcomes": "Níl toradh foghlama sa churaclam seo a oireann do na nótaí seo, mar sin níl aon cheann luaite.",
        "activities": "Eispéiris foghlama (dréacht le cúnamh AI)",
        "no_link": "(gan nasc leis an gcuraclam)",
        "footer": "Dréacht le cúnamh AI. Cóipeáladh foclaíocht na dtorthaí foghlama ón mbunfhoinse; níor gineadh í. "
                  "Déan athbhreithniú ar an dréacht agus cuir in eagar é sula n-úsáideann tú é.",
    },
}


def render_outcomes(outcome_ids: list[str], curriculum: Curriculum, language: str) -> str:
    """The verbatim outcomes block. Also exposed through the MCP server."""
    return "\n".join(f"- **{oid}** {curriculum.official_text(oid, language)}" for oid in outcome_ids)


def render_plan(plan: PlanSelection, curriculum: Curriculum, language: str) -> str:
    L = LABELS[language]
    ids = list(dict.fromkeys(a.outcome_id for a in plan.activities if a.outcome_id))
    parts = [
        f"# {L['title']}",
        f"## {L['outcomes']}",
        render_outcomes(ids, curriculum, language) if ids else L["no_outcomes"],
        f"## {L['activities']}",
        "\n".join(f"- **{a.outcome_id}** {a.text}" if a.outcome_id else f"- {L['no_link']} {a.text}"
                  for a in plan.activities),
        f"---\n_{L['footer']}_",
    ]
    return "\n\n".join(parts) + "\n"


def verify_document(document: str, curriculum: Curriculum, language: str) -> list[str]:
    """Every outcome line in the outcomes section must match the official wording.
    Returns a list of problems; empty means verified."""
    problems = []
    for oid, text in outcome_lines(document, LABELS[language]["outcomes"]):
        if oid not in curriculum.ids:
            problems.append(f"{oid}: not in the curriculum")
            continue
        r = curriculum.check_wording(oid, language, text)
        if not r.matches:
            problems.append(f"{oid}: {r.summary()}")
    return problems
