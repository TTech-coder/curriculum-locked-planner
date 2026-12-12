"""Does search_outcomes find the right outcome from a teacher's words? Offline: no model, no key.

It runs the MCP server's own search_outcomes over evals/search_cases.jsonl, against the real
NCCA Stage 3 sample by default. Each case names the outcome a teacher would expect. Cases for
topics that are NOT in the curriculum must return nothing, because a loosely related outcome
quoted word for word is still the wrong outcome.

The hard cases are kept in on purpose. They show what a keyword search can't do, so the
numbers say where it breaks, not just where it works.

    python evals/run_search_eval.py
    python evals/run_search_eval.py --data plugin/data          (the synthetic curriculum)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from plugin.mcp import server as mcp_server  # noqa: E402

DEFAULT_DATA = ROOT / "plugin" / "data" / "ncca-ste-stage3"
DEFAULT_CASES = ROOT / "evals" / "search_cases.jsonl"


def run(cases_path: Path = DEFAULT_CASES, data_dir: Path = DEFAULT_DATA) -> dict:
    cases = [json.loads(ln) for ln in cases_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    rows = []
    previous, mcp_server.DATA = mcp_server.DATA, Path(data_dir) / "curriculum.json"
    try:
        for c in cases:
            got = [o["id"] for o in mcp_server.search_outcomes(c["query"], c["language"])]
            ok = (not got) if c["expected"] is None else (c["expected"] in got)
            rows.append({**c, "got": got, "pass": ok})
    finally:
        mcp_server.DATA = previous
    summary = {"cases": len(rows)}
    for lang in ("en", "ga"):
        sub = [r for r in rows if r["expected"] and r["language"] == lang]
        summary[f"found_{lang}"] = f"{sum(r['pass'] for r in sub)}/{len(sub)}"
    neg = [r for r in rows if r["expected"] is None]
    summary["off_curriculum_empty"] = f"{sum(r['pass'] for r in neg)}/{len(neg)}"
    return {"summary": summary, "misses": [r for r in rows if not r["pass"]], "rows": rows}


def main(argv: list[str] | None = None) -> dict:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    ap.add_argument("--data", type=Path, default=DEFAULT_DATA, help="folder holding curriculum.json")
    args = ap.parse_args(argv)
    result = run(args.cases, args.data)
    print(json.dumps(result["summary"], indent=2))
    for r in result["misses"]:
        print(f"MISS {r['id']:7} {r['query']!r:28} expected {r['expected']}, got {r['got']}  {r.get('note', '')}")
    return result


if __name__ == "__main__":
    main()
