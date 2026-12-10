import json
import re
from pathlib import Path

import pytest

from locked_planner import Activity, PlanSelection, UnknownOutcomeError, generate, load_curriculum, render_plan
from locked_planner import checks
from locked_planner.curriculum import load_error_pairs
from locked_planner.fake import FakeClient
from locked_planner.schema import Finding, MeaningCheck, RepairedActivity

ROOT = Path(__file__).resolve().parents[1]
CUR = load_curriculum()


def plan(*pairs):
    return PlanSelection(activities=[Activity(outcome_id=i, text=t) for i, t in pairs])


# --- The core rule: official wording comes from data, never from the model -------------------

def test_model_schema_has_no_field_for_outcome_wording():
    assert set(Activity.model_fields) == {"outcome_id", "text"}
    assert set(PlanSelection.model_fields) == {"activities"}


@pytest.mark.parametrize("lang", ["en", "ga"])
@pytest.mark.parametrize("oid", CUR.ids)
def test_rendered_document_contains_official_wording_verbatim(oid, lang):
    doc = render_plan(plan((oid, "Children investigate.")), CUR, lang)
    assert CUR.official_text(oid, lang) in doc


def test_render_ignores_whatever_wording_the_model_had_in_mind():
    # Even if a model's activity text paraphrases an outcome, the outcomes block is copied from data.
    p = plan(("SCI.3", "Find out which materials let water pass."))
    doc = render_plan(p, CUR, "en")
    outcomes_block = doc.split("## Learning experiences")[0]
    assert "- **SCI.3** Investigate which materials let water through." in outcomes_block


def test_unknown_outcome_id_raises_on_lookup_and_halts_in_checks():
    with pytest.raises(UnknownOutcomeError):
        CUR.official_text("SCI.99", "en")
    flags = checks.check_outcome_ids(plan(("SCI.99", "x"), ("SCI.1", "y")), CUR)
    assert any(f.check == "unknown_outcome_id" and f.severity == "halt" for f in flags)


def test_restated_outcome_is_flagged_for_review():
    p = plan(("SCI.6", "Children make and test a simple circuit with a battery and a bulb."))
    flags = checks.check_no_restated_outcomes(p, CUR, "en")
    assert [f.check for f in flags] == ["restated_outcome"]


def test_ordinary_activity_is_not_flagged_as_restated():
    p = plan(("SCI.6", "In pairs, children connect wires to light a bulb, then add a switch."))
    assert checks.check_no_restated_outcomes(p, CUR, "en") == []


# --- Placeholder guards -----------------------------------------------------------------------

def test_nearby_does_not_mean_booked():
    p = plan(("SCI.8", "We will visit the park to look at litter."))
    assert checks.check_no_invented_bookings(p, "There's a park near the school.")
    assert not checks.check_no_invented_bookings(p, "The park visit is booked for Tuesday.")
    p_ga = plan(("SCI.8", "Tabharfaidh na páistí cuairt ar an bpáirc."))
    assert checks.check_no_invented_bookings(p_ga, "Tá páirc in aice na scoile.")


@pytest.mark.parametrize("notes,text", [
    ("Jack finds group work hard.", "Groups of two, with Jack working with the teacher."),
    ("Tá Aoife cúthail.", "Oibreoidh Aoife le cara."),
])
def test_child_name_from_notes_halts(notes, text):
    flags = checks.check_no_child_details(plan(("SCI.6", text)), notes)
    assert flags and flags[0].severity == "halt"


def test_english_leak_in_irish():
    bad = plan(("SCI.6", "The children will connect the battery to the bulb."))
    assert checks.check_english_leak(bad, "ga")[0].severity == "halt"
    ok = plan(("SCI.6", "Ceanglóidh na páistí an ceallra leis an mbolgán."))
    assert checks.check_english_leak(ok, "ga") == []
    assert checks.check_english_leak(bad, "en") == []


# --- Pipeline with a scripted client ----------------------------------------------------------

def test_english_plan_is_delivered_with_inserted_wording_and_no_meaning_check():
    fc = FakeClient({"PlanSelection": plan(("SCI.3", "Test fabrics at the sink."), ("SCI.4", "Sort the fabrics."))})
    r = generate("3rd class, materials", "en", client=fc)
    assert r.status == "delivered"
    assert CUR.official_text("SCI.3", "en") in r.document
    assert [c["output_format"].__name__ for c in fc.calls] == ["PlanSelection"]


def test_irish_plan_runs_separate_meaning_check():
    fc = FakeClient({
        "PlanSelection": plan(("SCI.6", "Ceanglóidh na páistí an ceallra leis an mbolgán.")),
        "MeaningCheck": MeaningCheck(findings=[]),
    })
    r = generate("Rang a ceathair, leictreachas", "ga", client=fc)
    assert r.status == "delivered"
    assert CUR.official_text("SCI.6", "ga") in r.document
    assert [c["output_format"].__name__ for c in fc.calls] == ["PlanSelection", "MeaningCheck"]
    assert fc.calls[1]["system"] != fc.calls[0]["system"]  # the checker is not the writer


def test_checker_findings_must_quote_real_words():
    fc = FakeClient({
        "PlanSelection": plan(("SCI.6", "Ceanglóidh na páistí an ceallra leis an mbolgán.")),
        "MeaningCheck": MeaningCheck(findings=[Finding(activity_index=0, quote="focal nach bhfuil ann",
                                                       issue="x", severity="halt", suggested_fix="y")]),
    })
    r = generate("notes", "ga", client=fc)
    assert r.status == "delivered" and r.discarded_findings == 1


def test_halt_is_repaired_by_section_then_delivered():
    bad = "Déanfaidh na páistí ciorcad a bhriseadh."
    good = "Déanfaidh na páistí ciorcad a thógáil."
    untouched = "Breathnóidh na páistí ar scáthanna sa chlós."
    finding = Finding(activity_index=0, quote="a bhriseadh", issue="Reverses the activity.",
                      severity="halt", suggested_fix="a thógáil")
    fc = FakeClient({
        "PlanSelection": plan(("SCI.6", bad), ("SCI.5", untouched)),
        "MeaningCheck": [MeaningCheck(findings=[finding]), MeaningCheck(findings=[])],
        "RepairedActivity": RepairedActivity(text=good),
    })
    r = generate("notes", "ga", client=fc)
    assert r.status == "delivered"
    assert good in r.document and bad not in r.document
    assert untouched in r.document  # only the flagged section was touched
    repair_calls = [c for c in fc.calls if c["output_format"].__name__ == "RepairedActivity"]
    assert len(repair_calls) == 1 and untouched not in repair_calls[0]["messages"][0]["content"]


def test_still_serious_after_one_repair_halts_and_delivers_nothing():
    finding = Finding(activity_index=0, quote="a bhriseadh", issue="Reverses.", severity="halt", suggested_fix="a thógáil")
    fc = FakeClient({
        "PlanSelection": plan(("SCI.6", "Déanfaidh na páistí ciorcad a bhriseadh.")),
        "MeaningCheck": MeaningCheck(findings=[finding]),
        "RepairedActivity": RepairedActivity(text="Déanfaidh na páistí ciorcad a bhriseadh."),
    })
    r = generate("notes", "ga", client=fc)
    assert r.status == "halted" and r.document is None


def test_unknown_id_halts_without_repair():
    fc = FakeClient({"PlanSelection": plan(("SCI.42", "Something."))})
    r = generate("notes", "en", client=fc)
    assert r.status == "halted"
    assert all(c["output_format"].__name__ == "PlanSelection" for c in fc.calls)


def test_review_flags_are_shown_to_the_teacher():
    fc = FakeClient({"PlanSelection": plan(("SCI.8", "We will visit the river to look for litter."))})
    r = generate("There's a river near the school.", "en", client=fc)
    assert r.status == "delivered" and "Check before use" in r.document


# --- Data and plugin consistency ---------------------------------------------------------------

def test_curriculum_is_bilingual_and_ids_unique():
    assert len(CUR.ids) == 8 == len(set(CUR.ids))
    for o in CUR.outcomes():
        assert o.text["en"].strip() and o.text["ga"].strip()


def test_error_pairs_match_skill_reference():
    pairs = load_error_pairs()["pairs"]
    ref = (ROOT / "plugin/skills/curriculum-locked-plan/reference/irish-error-patterns.md").read_text(encoding="utf-8")
    for p in pairs:
        assert p["right"] in ref and p["pattern"] in ref
        if p["wrong"]:
            assert p["wrong"] in ref
    assert {p["severity"] for p in pairs} == {"halt", "review", "clean"}


def test_plugin_manifests_are_valid_json_and_point_at_the_server():
    mcp = json.loads((ROOT / "plugin/.mcp.json").read_text())
    args = mcp["mcpServers"]["curriculum-locked"]["args"]
    assert args[0].endswith("/mcp/server.py") and (ROOT / "plugin/mcp/server.py").exists()
    json.loads((ROOT / "plugin/.claude-plugin/plugin.json").read_text())
    market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
    assert (ROOT / market["plugins"][0]["source"]).is_dir()
    skill = (ROOT / "plugin/skills/curriculum-locked-plan/SKILL.md").read_text()
    assert re.match(r"---\nname: curriculum-locked-plan\ndescription: .+\n---\n", skill)
