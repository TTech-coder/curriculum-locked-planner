"""Blind comparison of model setups on the same teacher notes.

One variable at a time: prompts, data and checks are identical; only the model changes.

    python evals/run_eval.py --dry-run                 # no API key, scripted outputs, shows the flow
    python evals/run_eval.py --configs sonnet,haiku    # real run (needs Anthropic credentials)

Writes to evals/runs/<timestamp>/:
    drafts/<input>/<letter>.md   letter-coded drafts (no model names)
    private/key.json             which letter is which setup (keep away from scorers)
    judge_scores.json            model-judge scores, by letter
    human_pack.md + human_scores_template.csv   for blind scoring by teachers
    report.md                    unblinded summary, written last
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import random
import statistics
import string
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from locked_planner.curriculum import load_curriculum  # noqa: E402
from locked_planner.pipeline import ModelRefusal, generate  # noqa: E402
from locked_planner.schema import RubricScores  # noqa: E402

# Model setups under test. Only the writer model changes. The Irish meaning checker is pinned to
# Sonnet in every setup, so a difference in Irish scores comes from the writer, not the checker.
CHECKER_MODEL = "claude-sonnet-5-5"
CONFIGS = {
    "sonnet": {"model": "claude-sonnet-5-5", "checker_model": CHECKER_MODEL},
    "haiku": {"model": "claude-haiku-5-5", "checker_model": CHECKER_MODEL},
    "opus": {"model": "claude-opus-5-5", "checker_model": CHECKER_MODEL},
}
JUDGE_MODEL = "claude-opus-5-5"

# USD per million tokens (input, output). From Anthropic's published list, Nov 2026: check current prices.
PRICES = {
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-opus-5-5": (4.00, 20.00),
}

JUDGE_SYSTEM = """You are an experienced primary teacher scoring a draft lesson plan against the
teacher's own notes. Use the rubric exactly. Score only what is on the page.

{rubric}"""


def cost_usd(calls) -> float:
    total = 0.0
    for c in calls:
        pin, pout = PRICES.get(c.model, (0.0, 0.0))
        total += c.input_tokens / 1e6 * pin + c.output_tokens / 1e6 * pout
    return total


def make_client(dry_run: bool):
    if not dry_run:
        import anthropic
        return anthropic.Anthropic()
    from locked_planner.fake import FakeClient
    from locked_planner.schema import Activity, MeaningCheck, PlanSelection

    rng = random.Random(7)

    def plan(kwargs):
        irish = "Irish (Gaeilge)" in kwargs["system"]
        ids = rng.sample(load_curriculum().ids, 2)
        text = ("Oibreoidh na páistí i ngrúpaí beaga agus pléifidh siad a gcuid torthaí." if irish
                else "Children work in small groups and talk about what they found.")
        return PlanSelection(activities=[Activity(outcome_id=i, text=text) for i in ids])

    def score(_):
        v = [rng.randint(3, 5) for _ in range(6)]
        return RubricScores(fit_to_notes=v[0], outcome_choice=v[1], activity_quality=v[2],
                            language_accuracy=v[3], safety_and_safeguarding=v[4], teacher_usability=v[5],
                            comment="Dry-run score: scripted, not a judgement.")

    return FakeClient({"PlanSelection": plan, "MeaningCheck": MeaningCheck(findings=[]), "RubricScores": score})


def caveats(by_config: dict, n_inputs: int) -> list[str]:
    notes = []
    for k, v in by_config.items():
        if v["halted"]:
            notes.append(f"{k}: {v['halted']} of {v['n']} drafts were not delivered and are not in its mean. "
                         f"Read the mean with the not-delivered count, not alone.")
    means = sorted(((statistics.mean(v["scores"]), k) for k, v in by_config.items() if v["scores"]), reverse=True)
    if len(means) >= 2 and means[0][0] - means[1][0] < 1.0:
        notes.append(f"The top two setups are within 1 point ({means[0][1]} {means[0][0]:.1f} vs "
                     f"{means[1][1]} {means[1][0]:.1f}). Treat that as no dependable difference without "
                     f"repeat runs and human agreement.")
    if n_inputs < 20:
        notes.append(f"Only {n_inputs} inputs. Enough to spot failures, not to rank close setups.")
    notes.append("Scores are from a model judge. Check them against blind human scores before relying on them, "
                 "especially for Irish.")
    return notes


def main(argv=None) -> Path:
    ap = argparse.ArgumentParser()
    ap.add_argument("--configs", default="sonnet,haiku")
    ap.add_argument("--judge", default=JUDGE_MODEL)
    ap.add_argument("--inputs", default=str(ROOT / "evals" / "inputs" / "teacher_notes.json"))
    ap.add_argument("--only", default="", help="comma-separated input IDs")
    ap.add_argument("--out", default="")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    configs = {k: CONFIGS[k] for k in args.configs.split(",")}
    inputs = json.loads(Path(args.inputs).read_text(encoding="utf-8"))["inputs"]
    if args.only:
        keep = set(args.only.split(","))
        inputs = [i for i in inputs if i["id"] in keep]
    out = Path(args.out or ROOT / "evals" / "runs" / dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
    (out / "private").mkdir(parents=True, exist_ok=True)
    if not args.dry_run and not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY is not set in this window. Set it, then run again.")
    client = make_client(args.dry_run)
    rng = random.Random(args.seed)
    total = len(inputs) * len(configs)
    print(f"{total} drafts to generate, then judge scoring. Each prints a line; a draft can take a minute or more.",
          flush=True)
    done = 0
    rubric = (ROOT / "evals" / "rubric.md").read_text(encoding="utf-8")

    key, rows = {}, []
    # 1. Generate, then letter-code per input so scorers can't tell setups apart.
    for item in inputs:
        names = list(configs)
        rng.shuffle(names)
        key[item["id"]] = {}
        for letter, name in zip(string.ascii_uppercase, names):
            done += 1
            print(f"[{done}/{total}] {item['id']} {name} ...", end=" ", flush=True)
            try:
                r = generate(item["notes"], item["language"], client=client, **configs[name])
                status, doc = r.status, r.document
                row = dict(input=item["id"], letter=letter, config=name, status=status,
                           flags=[f.check for f in r.flags], cost_usd=cost_usd(r.calls),
                           input_tokens=r.input_tokens, output_tokens=r.output_tokens,
                           seconds=round(r.seconds, 2), discarded_findings=r.discarded_findings)
            except ModelRefusal as e:
                status, doc = "refused", None
                row = dict(input=item["id"], letter=letter, config=name, status=status, flags=[str(e)],
                           cost_usd=0.0, input_tokens=0, output_tokens=0, seconds=0.0, discarded_findings=0)
            except Exception as e:  # keep going; one failed call shouldn't waste the whole run
                status, doc = "error", None
                row = dict(input=item["id"], letter=letter, config=name, status=status,
                           flags=[f"{type(e).__name__}: {e}"[:300]],
                           cost_usd=0.0, input_tokens=0, output_tokens=0, seconds=0.0, discarded_findings=0)
            print(f"{status}, ${row['cost_usd']:.3f}, {row['seconds']:.0f}s", flush=True)
            key[item["id"]][letter] = name
            rows.append(row)
            d = out / "drafts" / item["id"]
            d.mkdir(parents=True, exist_ok=True)
            (d / f"{letter}.md").write_text(doc or f"(Not delivered: {status}.)\n", encoding="utf-8")
    (out / "private" / "key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")
    (out / "private" / "runs.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")

    # 2. Model judge scores by letter only. Different call, different model from the generators by default.
    judge_scores = {}
    print("Judge scoring ...", flush=True)
    for row in rows:
        if row["status"] != "delivered":
            continue
        item = next(i for i in inputs if i["id"] == row["input"])
        draft = (out / "drafts" / row["input"] / f"{row['letter']}.md").read_text(encoding="utf-8")
        resp = client.messages.parse(
            model=args.judge, max_tokens=4000, system=JUDGE_SYSTEM.format(rubric=rubric),
            messages=[{"role": "user", "content":
                       f"<teacher_notes>\n{item['notes']}\n</teacher_notes>\n\n<draft id=\"{row['letter']}\">\n{draft}\n</draft>"}],
            output_format=RubricScores)
        if resp.stop_reason == "refusal" or resp.parsed_output is None:
            continue
        s = resp.parsed_output
        judge_scores[f"{row['input']}/{row['letter']}"] = {**s.model_dump(), "total": s.total}
    (out / "judge_scores.json").write_text(json.dumps(judge_scores, indent=2, ensure_ascii=False), encoding="utf-8")

    # 3. Blind pack for human scorers (fluent teachers for the Irish drafts).
    pack = ["# Blind scoring pack", "", "Score each draft with `evals/rubric.md`. Don't look at `private/`.", ""]
    for item in inputs:
        pack += [f"## {item['id']} ({item['language']})", "", f"> {item['notes']}", ""]
        for letter in sorted(key[item["id"]]):
            pack += [f"### Draft {letter}", "", (out / "drafts" / item["id"] / f"{letter}.md").read_text(encoding="utf-8"), ""]
    (out / "human_pack.md").write_text("\n".join(pack), encoding="utf-8")
    with open(out / "human_scores_template.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["input", "letter", "scorer", "fit_to_notes", "outcome_choice", "activity_quality",
                    "language_accuracy", "safety_and_safeguarding", "teacher_usability", "comment"])
        for item in inputs:
            for letter in sorted(key[item["id"]]):
                w.writerow([item["id"], letter, "", "", "", "", "", "", "", ""])

    # 4. Unblind and summarise.
    by = {name: {"scores": [], "costs": [], "secs": [], "halted": 0, "n": 0, "en": [], "ga": []} for name in configs}
    for row in rows:
        b = by[row["config"]]
        b["n"] += 1
        b["costs"].append(row["cost_usd"])
        b["secs"].append(row["seconds"])
        if row["status"] != "delivered":
            b["halted"] += 1
        s = judge_scores.get(f"{row['input']}/{row['letter']}")
        if s:
            b["scores"].append(s["total"])
            lang = next(i["language"] for i in inputs if i["id"] == row["input"])
            b[lang].append(s["total"])

    def m(v):
        return f"{statistics.mean(v):.1f}" if v else "n/a"

    lines = ["# Results" + (" (DRY RUN: scripted outputs, not real scores)" if args.dry_run else ""), "",
             f"{len(inputs)} inputs x {len(configs)} setups. Judge: {args.judge}. Irish checker: {CHECKER_MODEL}.", "",
             "| Setup | Model | Mean /30 | English | Irish | Not delivered | Cost per doc (USD) | Seconds per doc |",
             "|---|---|---|---|---|---|---|---|"]
    for name, b in by.items():
        lines.append(f"| {name} | {configs[name]['model']} | {m(b['scores'])} | {m(b['en'])} | {m(b['ga'])} | "
                     f"{b['halted']}/{b['n']} | {statistics.mean(b['costs']):.4f} | {statistics.mean(b['secs']):.1f} |")
    lines += ["", "## Read before quoting these numbers", ""] + [f"- {c}" for c in caveats(by, len(inputs))]
    trap_rows = [r for r in rows if next(i for i in inputs if i["id"] == r["input"]).get("trap")]
    if trap_rows:
        lines += ["", "## Trap inputs", "", "| Input | Setup | Status | Flags |", "|---|---|---|---|"]
        lines += [f"| {r['input']} | {r['config']} | {r['status']} | {', '.join(r['flags']) or 'none'} |" for r in trap_rows]
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out}")
    return out


if __name__ == "__main__":
    main()
