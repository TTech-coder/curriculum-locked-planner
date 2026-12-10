"""Read-only MCP server for the toy curriculum.

Tools let Claude look up outcome IDs and fetch the official wording, so the
wording travels by tool result instead of being typed by the model.

Run:  python plugin/mcp/server.py          (stdio)
Needs: pip install "mcp>=2"
"""

from __future__ import annotations

import json
import os
from pathlib import Path

DATA = Path(os.environ.get("CURRICULUM_DATA_DIR", Path(__file__).resolve().parents[1] / "data")) / "curriculum.json"


def _load() -> dict:
    raw = json.loads(DATA.read_text(encoding="utf-8"))
    return {o["id"]: o for o in raw["outcomes"]}


def list_outcomes(language: str = "en") -> list[dict]:
    """Every outcome: ID, strand and official wording in the given language ('en' or 'ga')."""
    return [{"id": o["id"], "strand": o["strand"], "text": o["text"][language]} for o in _load().values()]


def get_outcome_text(outcome_id: str, language: str = "en") -> str:
    """The exact official wording for one outcome. Paste it unchanged."""
    outcomes = _load()
    if outcome_id not in outcomes:
        raise ValueError(f"Unknown outcome ID: {outcome_id}. Call list_outcomes to see valid IDs.")
    return outcomes[outcome_id]["text"][language]


def render_outcomes(outcome_ids: list[str], language: str = "en") -> str:
    """A ready-made markdown block of the chosen outcomes with official wording. Paste it into the plan as is."""
    return "\n".join(f"- **{oid}** {get_outcome_text(oid, language)}" for oid in outcome_ids)


def build_server():
    from mcp.server.mcpserver import MCPServer

    server = MCPServer(
        "curriculum-locked",
        instructions="Read-only curriculum lookup. Official outcome wording must come from these tools, "
                     "never from the model's own words.",
    )
    for fn in (list_outcomes, get_outcome_text, render_outcomes):
        server.tool()(fn)
    return server


if __name__ == "__main__":
    build_server().run()
