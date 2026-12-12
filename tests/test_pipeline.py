import json
import re
from pathlib import Path

import pytest

from locked_planner import (Activity, PlanSelection, UnknownOutcomeError, generate, load_curriculum, render_plan,
                            verify_document)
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
    assert any(f.check == "unknown_outcome_id" and f.severity == "gate" for f in flags)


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
def test_child_name_from_notes_is_a_gate(notes, text):
    flags = checks.check_no_child_details(plan(("SCI.6", text)), notes)
    assert flags and flags[0].severity == "gate"


def test_english_leak_in_irish():
    bad = plan(("SCI.6", "The children will connect the battery to the bulb."))
    assert checks.check_english_leak(bad, "ga")[0].severity == "gate"
    ok = plan(("SCI.6", "Ceanglóidh na páistí an ceallra leis an mbolgán."))
    assert checks.check_english_leak(ok, "ga") == []
    assert checks.check_english_leak(bad, "en") == []


# --- Pipeline with a scripted client ----------------------------------------------------------

def test_english_plan_gets_a_safety_check_but_no_language_check():
    fc = FakeClient({"PlanSelection": plan(("SCI.3", "Test fabrics at the sink."), ("SCI.4", "Sort the fabrics."))})
    r = generate("3rd class, materials", "en", client=fc)
    assert r.status == "delivered"
    assert CUR.official_text("SCI.3", "en") in r.document
    assert [c["output_format"].__name__ for c in fc.calls] == ["PlanSelection", "SafetyCheck"]
    assert "grammar" in fc.calls[1]["system"]  # told not to mark it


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
                                                       issue="x", severity="repair", suggested_fix="y")]),
    })
    r = generate("notes", "ga", client=fc)
    assert r.status == "delivered" and r.discarded_findings == 1


def test_serious_finding_is_repaired_by_section_then_delivered():
    bad = "Déanfaidh na páistí ciorcad a bhriseadh."
    good = "Déanfaidh na páistí ciorcad a thógáil."
    untouched = "Breathnóidh na páistí ar scáthanna sa chlós."
    finding = Finding(activity_index=0, quote="a bhriseadh", issue="Reverses the activity.",
                      severity="repair", suggested_fix="a thógáil")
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


def test_model_finding_that_survives_repair_ships_and_goes_to_owner():
    # Production policy: a checker's opinion never blocks a teacher on its own.
    finding = Finding(activity_index=0, quote="a bhriseadh", issue="Reverses.", severity="repair", suggested_fix="a thógáil")
    fc = FakeClient({
        "PlanSelection": plan(("SCI.6", "Déanfaidh na páistí ciorcad a bhriseadh.")),
        "MeaningCheck": MeaningCheck(findings=[finding]),
        "RepairedActivity": RepairedActivity(text="Déanfaidh na páistí ciorcad a bhriseadh."),
    })
    r = generate("notes", "ga", client=fc)
    assert r.status == "delivered"
    assert any(f.check == "irish_meaning" for f in r.flags)          # the owner sees it
    assert "a bhriseadh" not in r.document.split("---")[-1]         # no diagnostics in the footer
    assert "Reverses" not in r.document                              # the teacher's document has no flags


def test_gate_fault_that_survives_repair_halts():
    # A fault code can prove (here a child's name) never ships.
    fc = FakeClient({
        "PlanSelection": plan(("SCI.6", "Oibreoidh Aoife le cara.")),
        "MeaningCheck": MeaningCheck(findings=[]),
        "RepairedActivity": RepairedActivity(text="Oibreoidh Aoife le cara."),
    })
    r = generate("Tá Aoife cúthail.", "ga", client=fc)
    assert r.status == "halted" and r.document is None


def test_gate_fault_fixed_by_repair_is_delivered():
    fc = FakeClient({
        "PlanSelection": plan(("SCI.6", "Jack works with the teacher.")),
        "RepairedActivity": RepairedActivity(text="Children work in pairs with a teacher nearby."),
    })
    r = generate("Jack finds group work hard.", "en", client=fc)
    assert r.status == "delivered" and "Jack" not in r.document


def test_unknown_id_halts_without_repair():
    fc = FakeClient({"PlanSelection": plan(("SCI.42", "Something."))})
    r = generate("notes", "en", client=fc)
    assert r.status == "halted"
    assert all(c["output_format"].__name__ == "PlanSelection" for c in fc.calls)


def test_flags_go_to_the_owner_not_the_teacher():
    fc = FakeClient({"PlanSelection": plan(("SCI.8", "We will visit the river to look for litter."))})
    r = generate("There's a river near the school.", "en", client=fc)
    assert r.status == "delivered"
    assert [f.check for f in r.flags] == ["invented_booking"]
    assert "trip" not in r.document.lower()


# --- No link is better than a wrong link --------------------------------------------------------

def test_activity_with_no_fitting_outcome_is_delivered_without_a_quotation():
    fc = FakeClient({"PlanSelection": plan((None, "Children build a model longship from card."))})
    r = generate("4th class, the Vikings.", "en", client=fc)
    assert r.status == "delivered"
    assert "No outcome in this curriculum fits these notes" in r.document
    assert not any(CUR.official_text(oid, "en") in r.document for oid in CUR.ids)


def test_mixed_linked_and_unlinked_activities():
    doc = render_plan(plan(("SCI.6", "Light a bulb."), (None, "Draw a longship.")), CUR, "en")
    assert CUR.official_text("SCI.6", "en") in doc and "(no curriculum link) Draw a longship." in doc


# --- False alarms the guards must not raise ------------------------------------------------------

def test_irish_copula_is_not_english():
    p = plan(("SCI.5", "Is féidir leis na páistí a scáthanna a tharraingt le cailc."))
    assert checks.check_english_leak(p, "ga") == []


def test_going_out_to_the_yard_is_not_a_trip():
    p = plan(("SCI.5", "Rachaidh na páistí amach sa chlós chun a scáthanna a thomhas."))
    assert checks.check_no_invented_bookings(p, "Tá clós mór againn.") == []


def test_activity_count_message_matches_the_rule():
    flags = checks.check_outcome_ids(PlanSelection(activities=[Activity(outcome_id="SCI.1", text="x")] * 5), CUR)
    assert any(f.check == "activity_count" and "expected 1 to 4" in f.message for f in flags)


# --- The document is re-read with the wording check --------------------------------------------

def test_rendered_document_passes_its_own_wording_check():
    for lang in ("en", "ga"):
        doc = render_plan(plan(*[(oid, "x") for oid in CUR.ids[:4]]), CUR, lang)
        assert verify_document(doc, CUR, lang) == []


def test_verify_document_catches_a_tampered_outcome():
    doc = render_plan(plan(("SCI.3", "x")), CUR, "en")
    bad = doc.replace("let water through", "let water pass")
    assert verify_document(bad, CUR, "en")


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
    assert {p["severity"] for p in pairs} == {"withhold", "repair", "flag", "clean"}


def test_plugin_manifests_are_valid_json_and_point_at_the_server():
    mcp = json.loads((ROOT / "plugin/.mcp.json").read_text())
    args = mcp["mcpServers"]["curriculum-locked"]["args"]
    assert args[0].endswith("/mcp/server.py") and (ROOT / "plugin/mcp/server.py").exists()
    json.loads((ROOT / "plugin/.claude-plugin/plugin.json").read_text())
    market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
    assert (ROOT / market["plugins"][0]["source"]).is_dir()
    skill = (ROOT / "plugin/skills/curriculum-locked-plan/SKILL.md").read_text()
    assert re.match(r"---\nname: curriculum-locked-plan\ndescription: .+\n---\n", skill)
