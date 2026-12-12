"""The real NCCA sample: count controls and checksums, as in the verification method."""

from pathlib import Path

from locked_planner import Activity, PlanSelection, load_curriculum, render_plan, verify_document

ROOT = Path(__file__).resolve().parents[1]
NCCA = load_curriculum(str(ROOT / "plugin/data/ncca-ste-stage3/curriculum.json"))
PAIR = {"AC": "SG", "AL": "FG", "CL": "CT", "C": "C", "DL": "FD", "M": "M", "W": "S"}


def test_twelve_stage_3_outcomes_in_both_languages():
    assert len(NCCA.ids) == 12
    for o in NCCA.outcomes():
        assert o.meta["stage"] == "3" and o.text["en"].strip() and o.text["ga"].strip()


def test_competency_initials_pair_row_by_row():
    # The printed initials act as a checksum that English and Irish rows line up.
    for o in NCCA.outcomes():
        assert [PAIR[c] for c in o.meta["competencies"]["en"]] == o.meta["competencies"]["ga"], o.id


def test_strands_and_pages_line_up():
    for o in NCCA.outcomes():
        assert o.strand_in("en") and o.strand_in("ga")
        assert o.meta["page"]["en"] == o.meta["page"]["ga"]


def test_no_competency_initials_left_in_the_wording():
    for o in NCCA.outcomes():
        for lang in ("en", "ga"):
            assert not o.text[lang].rstrip().endswith((" AL", " FG", " M", " CT", " CL", " W", " S")), o.id


def test_sample_is_marked_verified_and_the_sheet_is_signed():
    # Ciarán checked every statement against the printed page on 12 Dec 2026.
    assert NCCA.verified_against_print is True
    sheet = (ROOT / "plugin/data/ncca-ste-stage3/VERIFICATION.md").read_text(encoding="utf-8")
    assert "- [ ]" not in sheet and sheet.count("- [x]") == 24 and "Checked by: Ciarán Donnelly" in sheet


def test_real_outcomes_render_and_verify_in_both_languages():
    p = PlanSelection(activities=[Activity(outcome_id=oid, text="x") for oid in NCCA.ids[:4]])
    for lang in ("en", "ga"):
        assert verify_document(render_plan(p, NCCA, lang), NCCA, lang) == []


def test_search_in_irish_ignores_fadas():
    assert "STE3-ENF-3" in [o.id for o in NCCA.search("formhéadú", "ga")]
    assert "STE3-ENF-3" in [o.id for o in NCCA.search("formheadu", "ga")]


def test_irish_checker_examples_load_when_pointed_at_the_real_sample(monkeypatch):
    # Regression: with CURRICULUM_DATA_DIR set to the sample, every Irish plan failed before any API
    # call because error_pairs.json was looked for in the sample's folder (12 Dec 2026 live run).
    from locked_planner.curriculum import load_error_pairs
    monkeypatch.setenv("CURRICULUM_DATA_DIR", str(ROOT / "plugin/data/ncca-ste-stage3"))
    load_error_pairs.cache_clear()  # the loader caches; make sure this test really reads the files
    try:
        assert load_error_pairs()["pairs"]
    finally:
        load_error_pairs.cache_clear()


def test_irish_plan_runs_end_to_end_on_the_real_sample(monkeypatch):
    from locked_planner import generate
    from locked_planner.fake import FakeClient
    from locked_planner.schema import MeaningCheck
    monkeypatch.setenv("CURRICULUM_DATA_DIR", str(ROOT / "plugin/data/ncca-ste-stage3"))
    fc = FakeClient({"PlanSelection": PlanSelection(activities=[Activity(outcome_id="STE3-MAT-1", text="Déanfaidh na páistí ábhair a shórtáil.")]),
                     "MeaningCheck": MeaningCheck(findings=[])})
    r = generate("Rang a trí. Ábhair.", "ga", client=fc, curriculum=NCCA)
    assert r.status == "delivered" and NCCA.official_text("STE3-MAT-1", "ga") in r.document
