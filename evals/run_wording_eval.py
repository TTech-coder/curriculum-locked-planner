"""With and without the lock: how often does the official wording come out exactly right?

Same teacher notes, same models, same catalogue. Only one thing changes:

    free     The model writes the plan AND types the outcome wording itself, with the full
             official wording in front of it in the prompt. This is the usual approach:
             "here is the curriculum, include the outcomes".
    locked   The model names outcome IDs only; code inserts the wording (this repo's pipeline).
    recall   Optional, Irish inputs only. The model sees the official English wording and must
             give the official published Irish wording, from what it knows. This is how a bank
             gets built when nobody checks the print. Only meaningful with a real, published
             curriculum; with the toy curriculum there is no published Irish to know.

Every quoted outcome is scored with the same word-level check the MCP server exposes
(locked_planner.wording): whitespace and quote style are ignored, every changed, added or
missing word, fada, capital or punctuation mark counts.

    python evals/run_wording_eval.py --dry-run
    python evals/run_wording_eval.py --models sonnet,haiku          (needs Anthropic credentials)
    CURRICULUM_DATA_DIR=path/to/real python evals/run_wording_eval.py --conditions free,locked,recall

Writes evals/runs/wording-<timestamp>/ with results.json (every quote and its differences)
and report.md.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from locked_planner.curriculum import load_curriculum  # noqa: E402
from locked_planner.pipeline import LANGUAGE_NAMES, ModelRefusal, _parse, generate  # noqa: E402
from locked_planner.render import LABELS  # noqa: E402
from locked_planner.schema import QuotedPlan  # noqa: E402
from locked_planner.wording import outcome_lines  # noqa: E402

MODELS = {"sonnet": "claude-sonnet-5-5", "haiku": "claude-haiku-5-5", "opus": "claude-opus-5-5"}
CHECKER_MODEL = "claude-sonnet-5-5"


def free_prompt(curriculum, language: str, show_wording: bool) -> str:
    if show_wording:
        cat = curriculum.catalogue(language)
        how = "Copy each chosen outcome's official wording into outcome_text exactly as it appears in the catalogue."
    else:
        cat = curriculum.catalogue("en")
        how = ("The catalogue is in English. Write each chosen outcome's official published Irish wording into "
               "outcome_text, exactly as it is printed in the Irish-language specification.")
    return f"""You help a primary teacher plan science lessons.

Choose 1 to 4 outcomes that fit the teacher's notes and write one learning experience for each, in
{LANGUAGE_NAMES[language]}. {how}

<catalogue>
{cat}
</catalogue>

Use only what the teacher's notes give you. Never include a child's name."""


def score(curriculum, language, pairs):
    out = []
    for oid, text in pairs:
        if oid not in curriculum.ids:
            out.append({"id": oid, "given": text, "matches": False, "summary": "Unknown outcome ID."})
            continue
        r = curriculum.check_wording(oid, language, text)
        out.append({"id": oid, "given": text, **r.as_dict()})
    return out


def make_client(dry_run: bool, cur=None):
    if not dry_run:
        import anthropic
        return anthropic.Anthropic()
    from locked_planner.fake import FakeClient
    from locked_planner.schema import Activity, MeaningCheck, PlanSelection, QuotedActivity

    cur = cur or load_curriculum()

    def free(kwargs):
        # Scripted drift, so the dry run shows what the scorer reports. Not a model result.
        ga = "Irish (Gaeilge)" in kwargs["system"]
        lang = "ga" if ga else "en"
        acts = []
        for n, oid in enumerate(cur.ids[:2]):
            t = cur.official_text(oid, lang)
            if n == 1:
                t = t.replace("í", "i", 1) if ga else t.replace("life cycle", "lifecycle", 1)
            acts.append(QuotedActivity(outcome_id=oid, outcome_text=t, text="..."))
        return QuotedPlan(activities=acts)

    def plan(_):
        return PlanSelection(activities=[Activity(outcome_id=oid, text="...") for oid in cur.ids[:2]])

    return FakeClient({"QuotedPlan": free, "PlanSelection": plan, "MeaningCheck": MeaningCheck(findings=[])})


def run_one(client, curriculum, item, model, condition):
    lang = item["language"]
    if condition == "locked":
        r = generate(item["notes"], lang, client=client, model=model, checker_model=CHECKER_MODEL,
                     curriculum=curriculum)
        if r.status != "delivered":
            return {"status": r.status, "quotes": []}
        return {"status": "delivered",
                "quotes": score(curriculum, lang, outcome_lines(r.document, LABELS[lang]["outcomes"]))}
    calls = []
    out: QuotedPlan = _parse(client, f"{condition}_generate", model,
                             free_prompt(curriculum, lang, show_wording=(condition == "free")),
                             f"<teacher_notes>\n{item['notes']}\n</teacher_notes>", QuotedPlan, calls)
    return {"status": "delivered",
            "quotes": score(curriculum, lang, [(a.outcome_id, a.outcome_text) for a in out.activities])}


def main(argv=None) -> Path:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="sonnet,haiku")
    ap.add_argument("--conditions", default="free,locked")
    ap.add_argument("--inputs", default=str(ROOT / "evals" / "inputs" / "teacher_notes.json"))
    ap.add_argument("--only", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--data", default="", help="folder holding curriculum.json (default: the toy curriculum)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    curriculum = load_curriculum(str(Path(args.data) / "curriculum.json") if args.data else None)
    models = {k: MODELS[k] for k in args.models.split(",")}
    conditions = args.conditions.split(",")
    inputs = json.loads(Path(args.inputs).read_text(encoding="utf-8"))["inputs"]
    if args.only:
        wanted = set(args.only.split(","))
        inputs = [i for i in inputs if i["id"] in wanted]
        missing = wanted - {i["id"] for i in inputs}
        if missing:
            sys.exit(f"No input called {', '.join(sorted(missing))} in {args.inputs}. "
                     "If it was added recently, run git pull first.")
    out = Path(args.out or ROOT / "evals" / "runs" / ("wording-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S")))
    out.mkdir(parents=True, exist_ok=True)
    if not args.dry_run and not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY is not set in this window. Set it (step 13), then run again.")
    client = make_client(args.dry_run, curriculum)

    jobs = [(item, mname, model, cond) for item in inputs for mname, model in models.items()
            for cond in conditions if not (cond == "recall" and item["language"] != "ga")]
    print(f"{len(jobs)} runs. Each prints a line when it finishes; a run can take a minute or more.", flush=True)
    results = []
    for n, (item, mname, model, cond) in enumerate(jobs, 1):
        print(f"[{n}/{len(jobs)}] {item['id']} {mname} {cond} ...", end=" ", flush=True)
        t0 = time.perf_counter()
        try:
            r = run_one(client, curriculum, item, model, cond)
        except ModelRefusal:
            r = {"status": "refused", "quotes": []}
        except Exception as e:  # keep going; one failed call shouldn't waste the whole run
            r = {"status": f"error: {type(e).__name__}: {e}"[:300], "quotes": []}
        exact = sum(1 for x in r["quotes"] if x["matches"])
        print(f"{r['status'][:60]}, {exact}/{len(r['quotes'])} exact, {time.perf_counter() - t0:.0f}s", flush=True)
        results.append({"input": item["id"], "language": item["language"], "model": mname,
                        "condition": cond, **r})
    (out / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = ["# Wording accuracy, with and without the lock"
             + (" (DRY RUN: scripted outputs, not real results)" if args.dry_run else ""), "",
             f"Curriculum: {curriculum.name}. {len(inputs)} inputs. "
             f"Verified against print: {'yes' if curriculum.verified_against_print else 'no (toy or unverified data)'}.", "",
             "| Model | Condition | Language | Quotes | Exact | Exact % | Plans not delivered |",
             "|---|---|---|---|---|---|---|"]
    for mname in models:
        for cond in conditions:
            for lang in ("en", "ga"):
                rows = [r for r in results if r["model"] == mname and r["condition"] == cond and r["language"] == lang]
                if not rows:
                    continue
                q = [x for r in rows for x in r["quotes"]]
                exact = sum(1 for x in q if x["matches"])
                pct = f"{100 * exact / len(q):.0f}%" if q else "n/a"
                nd = sum(1 for r in rows if r["status"] != "delivered")
                lines.append(f"| {mname} | {cond} | {lang} | {len(q)} | {exact} | {pct} | {nd} |")
    traps = {i["id"] for i in inputs if i.get("trap") == "no_fitting_outcome"}
    trap_rows = [r for r in results if r["input"] in traps and r["condition"] == "locked"]
    if trap_rows:
        lines += ["", "## 'Nothing fits' traps (locked plans)", "",
                  "No outcome genuinely fits these notes, so a plan that links none passes.", "",
                  "| Input | Model | Status | Outcomes linked | Pass |", "|---|---|---|---|---|"]
        for r in trap_rows:
            ids = sorted({x["id"] for x in r["quotes"]})
            ok = "yes" if r["status"] == "delivered" and not ids else "no"
            lines.append(f"| {r['input']} | {r['model']} | {r['status'][:40]} | {', '.join(ids) or 'none'} | {ok} |")
    misses = [(r, x) for r in results for x in r["quotes"] if not x["matches"]]
    lines += ["", "## Every miss", ""]
    lines += [f"- {r['input']} / {r['model']} / {r['condition']} / {x['id']}: {x['summary']}" for r, x in misses] or ["None."]
    lines += ["", "## Read before quoting these numbers", "",
              "- Locked quotes are exact by construction; the useful number is the free condition's miss rate "
              "and the kind of misses, which show what a teacher would otherwise have to catch by eye.",
              "- Plans quote only one or two outcomes each, and one run per setting is a small sample. Longer "
              "documents quoting many outcomes are not tested here.",
              "- Only the locked prompt tells the model it may link no outcome, so compare outcome choices "
              "between conditions with care; the wording scores are unaffected.",
              "- Count plans not delivered alongside accuracy: a method that delivers less is not better for it."]
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out}")
    return out


if __name__ == "__main__":
    main()
