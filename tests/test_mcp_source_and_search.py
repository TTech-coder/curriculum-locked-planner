"""Read-only annotations, the curriculum_source tool, unsupported languages, and the search eval."""

import asyncio
import hashlib
from pathlib import Path

import pytest

from plugin.mcp import server as mcp_server

NCCA = Path(__file__).resolve().parents[1] / "plugin" / "data" / "ncca-ste-stage3" / "curriculum.json"


def test_every_tool_is_declared_read_only():
    pytest.importorskip("mcp")
    tools = asyncio.run(mcp_server.build_server().list_tools())
    assert len(tools) == 7
    for t in tools:
        a = t.annotations
        assert (a.read_only_hint, a.destructive_hint, a.open_world_hint) == (True, False, False), t.name


def test_curriculum_source_on_real_sample(monkeypatch):
    monkeypatch.setattr(mcp_server, "DATA", NCCA)
    src = mcp_server.curriculum_source()
    assert src["outcome_count"] == 12
    assert src["verified_against_print"] is True
    assert "NCCA" in src["source"]["attribution"]
    assert "CC BY 4.0" in src["source"]["licence"]
    assert src["data_sha256"] == hashlib.sha256(NCCA.read_bytes()).hexdigest()


def test_curriculum_source_on_synthetic_data_says_unverified():
    src = mcp_server.curriculum_source()
    assert src["verified_against_print"] is False
    assert src["outcome_count"] > 0


@pytest.mark.parametrize("call", [
    lambda: mcp_server.list_outcomes("fr"),
    lambda: mcp_server.search_outcomes("plants", "fr"),
    lambda: mcp_server.get_outcome_text("SCI.1", "fr"),
    lambda: mcp_server.check_outcome_wording("SCI.1", "x", "fr"),
    lambda: mcp_server.check_plan_outcomes("## Curriculum outcomes", "fr"),
])
def test_unsupported_language_is_a_clear_error_not_a_fallback(call):
    with pytest.raises(ValueError, match="Do not translate"):
        call()


def test_search_eval_baseline_holds():
    from evals import run_search_eval

    before = mcp_server.DATA
    s = run_search_eval.run()["summary"]
    assert mcp_server.DATA == before                      # the eval restores the data path
    assert s["off_curriculum_empty"] == "3/3"
    assert int(s["found_en"].split("/")[0]) >= 11
    assert int(s["found_ga"].split("/")[0]) >= 9


@pytest.mark.parametrize("name, args, fragment", [
    ("get_outcome_text", {"outcome_id": "SCI.0"}, "search_outcomes"),
    ("get_outcome_text", {"outcome_id": "SCI.1", "language": "fr"}, "Do not translate"),
])
def test_error_messages_reach_the_model(name, args, fragment):
    pytest.importorskip("mcp")
    from mcp.client import Client

    async def go():
        async with Client(mcp_server.build_server()) as c:
            return await c.call_tool(name, args)

    r = asyncio.run(go())
    assert r.is_error
    assert fragment in r.content[0].text


def test_tool_schemas_survive_the_error_wrapper():
    pytest.importorskip("mcp")
    tools = {t.name: t for t in asyncio.run(mcp_server.build_server().list_tools())}
    assert set(tools["check_outcome_wording"].input_schema["properties"]) == {"outcome_id", "text", "language"}
    assert "Paste it unchanged" in tools["get_outcome_text"].description
