"""Read-only MCP server for curriculum outcomes.

The wording travels by tool result instead of being typed by the model, and
check_plan_outcomes lets Claude prove the pasted wording is still exact before
it hands a plan back.

Tools:
    list_outcomes         every outcome ID, strand and official wording
    search_outcomes       outcomes matching a keyword (case and fadas ignored)
    get_outcome_text      the exact wording for one outcome
    render_outcomes       a ready-made block of chosen outcomes
    check_outcome_wording compare one piece of text with the official wording
    check_plan_outcomes   check every outcome line in a finished plan

Run:  python plugin/mcp/server.py          (stdio)
Needs: pip install "mcp>=2"
Data: set CURRICULUM_DATA_DIR to use another curriculum.json.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wording import compare, fold, outcome_lines  # noqa: E402  (stdlib-only copy of locked_planner.wording)

DATA = Path(os.environ.get("CURRICULUM_DATA_DIR", Path(__file__).resolve().parents[1] / "data")) / "curriculum.json"


def _load() -> dict:
    raw = json.loads(DATA.read_text(encoding="utf-8"))
    return {o["id"]: o for o in raw["outcomes"]}


def _text(outcome_id: str, language: str) -> str:
    outcomes = _load()
    if outcome_id not in outcomes:
        raise ValueError(f"Unknown outcome ID: {outcome_id}. Call list_outcomes or search_outcomes to see valid IDs.")
    return outcomes[outcome_id]["text"][language]


def _strand(o: dict, language: str) -> str:
    return o["strand"][language] if isinstance(o["strand"], dict) else o["strand"]


def list_outcomes(language: str = "en") -> list[dict]:
    """Every outcome: ID, strand and official wording in the given language ('en' or 'ga')."""
    return [{"id": o["id"], "strand": _strand(o, language), "text": o["text"][language]} for o in _load().values()]


def search_outcomes(keyword: str, language: str = "en") -> list[dict]:
    """Outcomes whose wording or strand contains the keyword. Case and fadas are ignored for searching."""
    k = fold(keyword)
    return [o for o in list_outcomes(language) if k in fold(o["text"]) or k in fold(o["strand"])]


def get_outcome_text(outcome_id: str, language: str = "en") -> str:
    """The exact official wording for one outcome. Paste it unchanged."""
    return _text(outcome_id, language)


def render_outcomes(outcome_ids: list[str], language: str = "en") -> str:
    """A ready-made markdown block of the chosen outcomes with official wording. Paste it into the plan as is."""
    return "\n".join(f"- **{oid}** {_text(oid, language)}" for oid in outcome_ids)


def check_outcome_wording(outcome_id: str, text: str, language: str = "en") -> dict:
    """Compare text with the official wording of one outcome. Whitespace and straight versus curly
    quotes are ignored; any changed, added or missing word, fada, capital or punctuation mark is reported."""
    return compare(_text(outcome_id, language), text).as_dict()


def check_plan_outcomes(plan: str, language: str = "en") -> dict:
    """Check every '- **ID** wording' line in the plan's curriculum outcomes section (the section whose
    heading contains 'outcomes' or 'Torthaí'). Returns all_match and one result per line."""
    outcomes = _load()
    marker = "Torthaí" if language == "ga" else "outcomes"
    results = []
    for oid, text in outcome_lines(plan, marker):
        if oid not in outcomes:
            results.append({"id": oid, "matches": False, "summary": "Not an outcome ID in this curriculum."})
        else:
            results.append({"id": oid, **compare(outcomes[oid]["text"][language], text).as_dict()})
    if not results:
        return {"all_match": False, "results": [], "summary": "No outcome lines found in an outcomes section."}
    return {"all_match": all(r["matches"] for r in results), "results": results}


TOOLS = (list_outcomes, search_outcomes, get_outcome_text, render_outcomes,
         check_outcome_wording, check_plan_outcomes)


def build_server():
    from mcp.server.mcpserver import MCPServer

    server = MCPServer(
        "curriculum-locked",
        instructions="Read-only curriculum lookup. Official outcome wording must come from these tools, "
                     "never from the model's own words. Before returning a plan, call check_plan_outcomes.",
    )
    for fn in TOOLS:
        server.tool()(fn)
    return server


if __name__ == "__main__":
    build_server().run()
