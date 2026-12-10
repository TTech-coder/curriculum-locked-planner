# Curriculum-locked planner

**The model chooses curriculum outcome IDs. Code inserts the official wording, word for word.**

This is a small, working demo of the method behind [TeachersTech](https://teacherstech.ie), a live
service that turns Irish primary teachers' own notes into curriculum-grounded plans in English and
Irish. The production system stays private. This repo shows the method with a **made-up curriculum**
and **made-up examples**, so anyone can run it, read it and adapt it for another country or language.

## Why lock the curriculum

Teachers are accountable for the official wording of their curriculum. A language model asked to
"include the learning outcomes" will often reword them slightly, and in a lower-resource language
such as Irish it can produce fluent wording that no official document ever printed. Checking every
outcome by eye on every plan isn't realistic.

So the model never writes official text. It names outcomes by ID, and code copies the wording from a
verified source. In this repo that rule is structural, not a prompt instruction: the model's output
schema has no field for outcome wording (`src/locked_planner/schema.py`), and tests fail if the
rendered document doesn't contain the exact source text.

## What's in it

```
plugin/                              A Claude Code plugin (Skill plus MCP server)
  skills/curriculum-locked-plan/     The planning workflow as a Claude Skill
  mcp/server.py                      Read-only MCP server: list_outcomes, get_outcome_text, render_outcomes
  data/curriculum.json               Toy bilingual curriculum: 8 outcomes, English and Irish (FICTIONAL)
  data/error_pairs.json              Made-up Irish before-and-after error pairs, with severity tiers
src/locked_planner/                  The same method as an API pipeline
  pipeline.py                        Generate, check, repair by section, then render or halt
  checks.py                          Deterministic checks (code, not a model)
  render.py                          Where official wording enters the document
evals/                               Blind comparison harness: rubric, letter-coded drafts, cost, latency
tests/                               40 offline tests; no API key needed
```

### The pipeline

```
teacher notes
  -> model chooses outcome IDs and writes the activities      generate
  -> deterministic checks                                     code
  -> Irish meaning check, in a separate call                  check (Irish only)
  -> repair only the flagged activity, once                   repair by section
  -> re-check; still serious? halt and deliver nothing        gate
  -> code inserts the official outcome wording                render
```

Design choices, each tested:

- **Official text is inserted, never generated.** Unknown IDs halt the run.
- **The writer doesn't grade its own work.** The Irish meaning check is a separate call with its own
  prompt, fed with worked before-and-after error pairs, because concrete examples work far better
  than instructions such as "do not invent words".
- **The checker is checked too.** A finding must quote words that are really in the text, or it's
  discarded. Correct Irish is included as a "do not flag" example, because false alarms cost
  teachers time.
- **Severity tiers.** `halt` (meaning changed, unsafe, nonsense) stops delivery. `review` (a mutation,
  a stray English word) is shown to the teacher. A checker that halts on everything is as unusable
  as one that halts on nothing.
- **Repair by section, not by rewrite.** Only the flagged activity is sent back, once. A global "improve
  the whole document" pass tends to fix some errors and create new ones elsewhere.
- **Placeholder safeguarding guards.** A child's name from the notes must not reach the plan, and a
  park "near the school" doesn't mean a visit is booked. These are deliberately simple; they show
  where such rules sit in the pipeline.
- **Teacher as final gate.** Every document is marked as an AI-assisted draft.

## Run it

```bash
pip install -e ".[dev]"
python -m pytest                          # 40 tests, offline
python evals/run_eval.py --dry-run        # whole eval flow with scripted outputs, no API key
```

With Anthropic credentials (`ant auth login`, or set `ANTHROPIC_API_KEY`):

```python
import anthropic
from locked_planner import generate

r = generate("Rang a ceathair. Leictreachas. Tá sé threalamh againn.", "ga", client=anthropic.Anthropic())
print(r.status)
print(r.document)
```

```bash
python evals/run_eval.py --configs sonnet,haiku     # real blind comparison: 12 inputs x 2 setups
```

### As a Claude Code plugin

```bash
pip install "mcp>=2"
claude plugin marketplace add ./curriculum-locked-planner
claude plugin install curriculum-locked-planning@curriculum-locked-planner
```

Then ask Claude Code for a plan from your notes. The Skill fetches the official wording from the MCP
server and pastes it unchanged.

## The evaluation harness

`evals/run_eval.py` changes one variable at a time: prompts, data and checks stay fixed and only the
model changes. Drafts are letter-coded per input, the key goes in `private/`, and a model judge
scores by letter against `evals/rubric.md` (6 criteria, out of 30). It also writes a blind pack and
a score sheet for human scorers, and records cost and latency per document.

The report warns when the top two setups are within a point, when the sample is small, and that
model-judge scores need checking against blind human scores, especially in Irish. I learned that
the hard way: a 0.2-point gap between two models in a real comparison was not a real difference.

## Results

Not run yet in this repo. [Add the live run's table here, with the date and models.]

## How this was built

I built this with Claude Code. I designed the method, the rules and the tests it had to pass, and I
checked the Irish; Claude wrote most of the code. That is also how the production system was built.

## Adapting it

See [ADAPTING.md](ADAPTING.md) for using another curriculum or language.

## Licence

Apache-2.0. The curriculum, error pairs and teacher notes in this repo are fictional and written for
the demo.
