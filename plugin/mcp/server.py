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
    curriculum_source     where the wording comes from: source, licence, attribution, print check,
                          and a SHA-256 fingerprint of the data file

Every tool is read-only and touches nothing outside the curriculum file.

Run:  python plugin/mcp/server.py          (stdio)
Needs: pip install "mcp>=2"
Data: set CURRICULUM_DATA_DIR to use another curriculum.json.
"""

from __future__ import annotations

import functools
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wording import compare, fold, outcome_lines  # noqa: E402  (stdlib-only copy of locked_planner.wording)

DATA = Path(os.environ.get("CURRICULUM_DATA_DIR", Path(__file__).resolve().parents[1] / "data")) / "curriculum.json"


def _raw() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def _load() -> dict:
    return {o["id"]: o for o in _raw()["outcomes"]}


def _check_language(language: str) -> None:
    """Refuse a language the curriculum doesn't have, instead of failing with a KeyError or falling back."""
    available = _raw().get("languages", ["en", "ga"])
    if language not in available:
        raise ValueError(f"This curriculum has no '{language}' wording. Available: {', '.join(available)}. "
                         "Do not translate official wording yourself.")


def _text(outcome_id: str, language: str) -> str:
    _check_language(language)
    outcomes = _load()
    if outcome_id not in outcomes:
        raise ValueError(f"Unknown outcome ID: {outcome_id}. Call list_outcomes or search_outcomes to see valid IDs.")
    return outcomes[outcome_id]["text"][language]


def _strand(o: dict, language: str) -> str:
    return o["strand"][language] if isinstance(o["strand"], dict) else o["strand"]


def list_outcomes(language: str = "en") -> list[dict]:
    """Every outcome: ID, strand and official wording in the given language ('en' or 'ga')."""
    _check_language(language)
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
    _check_language(language)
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


def curriculum_source() -> dict:
    """Where the wording comes from: curriculum name, source, licence and attribution, whether every
    statement was checked against the printed page, and a SHA-256 fingerprint of the data file.
    Include the attribution when you hand official wording to someone else."""
    raw = _raw()
    return {
        "name": raw.get("name"),
        "notice": raw.get("notice"),
        "languages": raw.get("languages"),
        "outcome_count": len(raw["outcomes"]),
        "source": raw.get("source"),
        "verified_against_print": raw.get("verified_against_print", False),
        "verification": raw.get("verification"),
        "verified_on": raw.get("verified_on"),
        "data_sha256": hashlib.sha256(DATA.read_bytes()).hexdigest(),
    }


TOOLS = (list_outcomes, search_outcomes, get_outcome_text, render_outcomes,
         check_outcome_wording, check_plan_outcomes, curriculum_source)


def build_server():
    from mcp.server.mcpserver import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
    from mcp.types import ToolAnnotations

    def model_visible_errors(fn):
        """The MCP SDK hides the message of an unexpected exception and sends only "Error executing
        tool". Re-raise our ValueErrors as ToolError so Claude sees the message, including what to
        do next (e.g. "Call list_outcomes or search_outcomes to see valid IDs")."""
        @functools.wraps(fn)
        def wrapped(*args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except ValueError as exc:
                raise ToolError(str(exc)) from None
        return wrapped

    server = MCPServer(
        "curriculum-locked",
        instructions="Read-only curriculum lookup. Official outcome wording must come from these tools, "
                     "never from the model's own words. Before returning a plan, call check_plan_outcomes.",
    )
    # Tell clients these tools only read: no writes, no side effects, nothing outside the data file.
    read_only = ToolAnnotations(read_only_hint=True, destructive_hint=False,
                                idempotent_hint=True, open_world_hint=False)
    for fn in TOOLS:
        server.tool(annotations=read_only)(model_visible_errors(fn))
    return server


if __name__ == "__main__":
    build_server().run()
