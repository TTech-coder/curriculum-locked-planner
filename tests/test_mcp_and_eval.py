import asyncio
import json

import pytest

from locked_planner import load_curriculum
from plugin.mcp import server as mcp_server

CUR = load_curriculum()


@pytest.mark.parametrize("lang", ["en", "ga"])
def test_mcp_tools_return_official_wording(lang):
    listed = mcp_server.list_outcomes(lang)
    assert [o["id"] for o in listed] == CUR.ids
    for oid in CUR.ids:
        assert mcp_server.get_outcome_text(oid, lang) == CUR.official_text(oid, lang)
    block = mcp_server.render_outcomes(["SCI.1", "SCI.5"], lang)
    assert CUR.official_text("SCI.5", lang) in block


def test_mcp_unknown_id_is_an_error():
    with pytest.raises(ValueError):
        mcp_server.get_outcome_text("SCI.0")


def test_mcp_server_registers_seven_read_only_tools():
    pytest.importorskip("mcp")
    srv = mcp_server.build_server()
    tools = asyncio.run(srv.list_tools())
    assert sorted(t.name for t in tools) == ["check_outcome_wording", "check_plan_outcomes", "curriculum_source", "get_outcome_text",
                                             "list_outcomes", "render_outcomes", "search_outcomes"]


def test_dry_run_eval_is_blind_and_complete(tmp_path):
    from evals import run_eval

    out = run_eval.main(["--dry-run", "--out", str(tmp_path / "run"), "--seed", "1"])
    key = json.loads((out / "private" / "key.json").read_text())
    assert len(key) == 16
    for input_id, letters in key.items():
        assert sorted(letters) == ["A", "B"] and sorted(letters.values()) == ["haiku", "sonnet"]
        for letter in letters:
            draft = (out / "drafts" / input_id / f"{letter}.md").read_text()
            assert "sonnet" not in draft.lower() and "haiku" not in draft.lower() and "claude" not in draft.lower()
    pack = (out / "human_pack.md").read_text()
    assert "sonnet" not in pack.lower() and "haiku" not in pack.lower()
    report = (out / "report.md").read_text()
    assert "DRY RUN" in report and "Read before quoting" in report
