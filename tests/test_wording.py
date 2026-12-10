"""The wording check: the rule from the project brief, one test per clause."""

import json
from pathlib import Path

import pytest

from locked_planner import load_curriculum, render_plan, Activity, PlanSelection
from locked_planner.wording import compare
from plugin.mcp import server as mcp_server

ROOT = Path(__file__).resolve().parents[1]
CUR = load_curriculum()
OFF = "Investigate which materials let water through."


def test_identical_text_matches():
    assert compare(OFF, OFF).matches


def test_whitespace_and_line_breaks_are_ignored():
    assert compare(OFF, "  Investigate which\nmaterials   let water through. ").matches


def test_straight_and_curly_quotes_are_the_same():
    assert compare("the children's work", "the children’s work").matches
    assert compare('a "fair" test', "a “fair” test").matches


def test_composed_and_decomposed_fadas_are_the_same():
    composed = "Ábhair"
    decomposed = "Ábhair"
    assert compare(composed, decomposed).matches


@pytest.mark.parametrize("given,change", [
    ("Investigate which materials let the water through.", "added"),
    ("Investigate which materials let through.", "missing"),
    ("Investigate which materials let water pass.", "changed"),
])
def test_word_changes_are_reported(given, change):
    r = compare(OFF, given)
    assert not r.matches and [d["change"] for d in r.differences] == [change]


def test_missing_fada_is_a_changed_word():
    r = compare("Fiosrú a dhéanamh ar na hábhair", "Fiosru a dhéanamh ar na hábhair")
    assert not r.matches and r.differences == [{"change": "changed", "official": "Fiosrú", "given": "Fiosru"}]


def test_added_fada_is_a_changed_word():
    assert not compare("Ciorcad simplí", "Cíorcad simplí").matches


def test_case_and_punctuation_are_significant():
    assert not compare(OFF, OFF.lower()).matches
    assert not compare(OFF, OFF.rstrip(".")).matches


def test_summary_says_exactly_what_differs():
    s = compare(OFF, "Investigate which materials let water pass.").summary()
    assert "'through.' became 'pass.'" in s


# --- MCP tools ----------------------------------------------------------------------------------

def test_mcp_check_outcome_wording():
    assert mcp_server.check_outcome_wording("SCI.3", OFF, "en")["matches"]
    r = mcp_server.check_outcome_wording("SCI.3", "Investigate which materials let water pass.", "en")
    assert not r["matches"] and r["differences"]


@pytest.mark.parametrize("lang", ["en", "ga"])
def test_mcp_check_plan_outcomes_passes_a_rendered_plan(lang):
    doc = render_plan(PlanSelection(activities=[Activity(outcome_id="SCI.3", text="x"),
                                                Activity(outcome_id="SCI.7", text="y")]), CUR, lang)
    r = mcp_server.check_plan_outcomes(doc, lang)
    assert r["all_match"] and [x["id"] for x in r["results"]] == ["SCI.3", "SCI.7"]


def test_mcp_check_plan_outcomes_catches_a_retyped_line():
    doc = render_plan(PlanSelection(activities=[Activity(outcome_id="SCI.7", text="y")]), CUR, "ga")
    retyped = doc.replace("ar feadh seachtaine", "thar sheachtain")
    r = mcp_server.check_plan_outcomes(retyped, "ga")
    assert not r["all_match"]


def test_mcp_check_plan_outcomes_ignores_activity_lines():
    # Activity lines also start "- **ID**"; only the outcomes section is checked.
    doc = render_plan(PlanSelection(activities=[Activity(outcome_id="SCI.3", text="Test fabrics.")]), CUR, "en")
    assert mcp_server.check_plan_outcomes(doc, "en")["all_match"]


def test_mcp_check_plan_outcomes_with_no_outcomes_section_does_not_pass():
    assert not mcp_server.check_plan_outcomes("# A plan\n\nNo outcomes here.", "en")["all_match"]


def test_search_ignores_case_and_fadas_but_check_does_not():
    assert [o["id"] for o in mcp_server.search_outcomes("ghrupail", "ga")] == ["SCI.4"]
    assert [o.id for o in CUR.search("CIRCUIT", "en")] == ["SCI.6"]
    assert [o.id for o in CUR.search("materials", "en")] == ["SCI.3", "SCI.4"]


def test_mcp_copy_of_wording_module_is_identical():
    a = (ROOT / "src/locked_planner/wording.py").read_bytes()
    b = (ROOT / "plugin/mcp/wording.py").read_bytes()
    assert a == b, "plugin/mcp/wording.py must be an exact copy of src/locked_planner/wording.py"


# --- With-and-without eval ----------------------------------------------------------------------

def test_wording_eval_dry_run_scores_drift(tmp_path):
    from evals import run_wording_eval

    out = run_wording_eval.main(["--dry-run", "--out", str(tmp_path / "w"), "--only", "en1,ga1"])
    results = json.loads((out / "results.json").read_text(encoding="utf-8"))
    free = [x for r in results if r["condition"] == "free" for x in r["quotes"]]
    locked = [x for r in results if r["condition"] == "locked" for x in r["quotes"]]
    assert locked and all(x["matches"] for x in locked)
    assert any(not x["matches"] for x in free)  # the scripted drift is caught
    report = (out / "report.md").read_text(encoding="utf-8")
    assert "DRY RUN" in report and "Every miss" in report


def test_wording_eval_recall_runs_on_irish_only_and_shows_english_wording(tmp_path):
    from evals import run_wording_eval
    from locked_planner import load_curriculum as lc

    out = run_wording_eval.main(["--dry-run", "--out", str(tmp_path / "r"), "--only", "en1,ga1",
                                 "--conditions", "recall"])
    results = json.loads((out / "results.json").read_text(encoding="utf-8"))
    assert {r["language"] for r in results} == {"ga"}
    prompt = run_wording_eval.free_prompt(lc(), "ga", show_wording=False)
    assert CUR.official_text("SCI.3", "en") in prompt and CUR.official_text("SCI.3", "ga") not in prompt
