# Curriculum-locked planner

**Claude chooses the curriculum outcomes. Code inserts the official wording, word for word.**

I'm a primary school teacher in Dublin. I run [TeachersTech](https://teacherstech.ie), which turns
teachers' own notes into planning drafts in English and Irish. This repo is a small, open version of
the method behind it, built so anyone can run it, read it and adapt it for another curriculum or
language. The production system stays private; nothing in here is copied from it.

## The problem

A teacher's plan quotes the official curriculum, and the principal signs it. Ask a language model to
"include the learning outcomes" and it will usually give you something close. Close isn't good
enough: a word changes, a clause goes missing, and in Irish you can get fluent, confident wording
that no official document ever printed.

I learned how big that gap is the hard way. In July 2026 I built a bank of the new curriculum's
Learning Outcomes in English and Irish, partly by copying text out of the official PDFs and partly
with AI models that searched for the wording and returned it. Later I compared the bank with the
printed specifications. For Social and Environmental Education, all 65 English outcomes matched the
page. Only 1 of the 65 Irish outcomes did. Across four curriculum areas (Wellbeing, STE, SEE and
Arts), 252 of the 346 Irish outcomes in my bank differed from the print. That count includes every
difference, from a missing fada to a paraphrased phrase to wording that was never on the page; I
didn't grade how serious each one was. It all looked finished.

To be clear about what this shows: these were errors in *my* bank, made by my process. They aren't
errors in the NCCA's specifications, and they aren't a general failure rate for AI-written Irish.

Nobody can check every outcome by eye on every plan. So the model doesn't get to write them.

## The method

1. **Claude chooses, code prints.** The model names outcomes by ID. Its output has no field for
   outcome wording at all (`src/locked_planner/schema.py`). Code copies the wording from a verified
   source.
2. **Check the finished document anyway.** The plan is re-read with a word-level wording check before
   it goes out. If it ever failed, the plan would stop.
3. **No link is better than a wrong link.** If nothing in the curriculum fits the teacher's notes,
   the plan says so instead of quoting something loosely related.
4. **A separate checker.** The writer doesn't mark its own work. For Irish plans, a second call checks
   the Irish and the safety of each activity, taught with worked before-and-after examples, including
   correct Irish it must not flag. For English plans, a second call checks safety only (unsafe
   instructions, safeguarding, a child's personal details), not grammar or style. Either way, findings
   must quote words that are really in the text, or they're thrown out.
5. **Repair one section, once.** Only the flagged activity goes back. Rewriting the whole document to
   fix one sentence tends to break something else.
6. **What happens to a problem depends on how serious it is, not only on who found it.**
   - Faults code can prove (an outcome ID that doesn't exist, a child's name from the notes, Irish
     that is mostly English, unreadable model output) get one repair or retry, then stop the plan.
   - A possible safety, safeguarding or privacy risk found by the model checker (say, children told
     to open a battery) gets one repair. If it's still there, the plan is **held for a person to
     review** and doesn't reach the teacher. The checker may be wrong, so this sends the doubt to a
     human rather than treating it as proven. This applies in both languages. Until 12 December
     the model checker ran on Irish plans only, so English plans had no model safety check; I found
     that gap after the evaluations below and closed it.
   - Other model findings (a meaning slip, a mutation) get one repair; if they survive, the plan
     still goes out and the finding goes to the owner. A checker's false alarm about grammar
     shouldn't block a teacher.
   - Flags never appear in the teacher's document.
7. **The teacher stays the author.** Every plan is marked as an AI-assisted draft to read and edit.

## The wording rule

One rule, used by the pipeline, the MCP server and the evals (`src/locked_planner/wording.py`):

- Whitespace and line breaks don't count. Neither do straight versus curly quotes and apostrophes.
- Everything else does: a changed, added or missing word, a fada, a capital, a full stop.

It reports exactly what differs, for example: `'ar feadh seachtaine.' became 'thar sheachtain.'`

## What's in it

```
plugin/data/ncca-ste-stage3/         Real sample: the 12 Stage 3 STE Learning Outcomes, English and Irish,
                                     with printed page numbers and a signed print check. The plugin's default
plugin/                              A Claude Code plugin: a Skill plus an MCP server
  mcp/server.py                      Read-only tools: list, search, get and render outcomes;
                                     check one outcome's wording, or every outcome in a finished plan
  skills/curriculum-locked-plan/     The planning workflow as a Skill. It must pass the wording check
                                     before it hands a plan back
  data/curriculum.json               A tiny SYNTHETIC curriculum used by the tests (not NCCA material)
  data/error_pairs.json              Made-up Irish error examples, with severity tiers
src/locked_planner/                  The same method as an API pipeline
evals/
  run_wording_eval.py                With and without the lock: how often is the wording exactly right?
  run_eval.py                        Blind comparison of models: rubric, letter-coded drafts, cost, time
tools/extract_ste_stage3.py          How the real sample was taken from the PDFs
tests/                               105 offline tests; no API key needed
```

The tests use scripted model outputs, so they prove the plumbing, not the models. The evals are for
the models. `tests/test_adversarial.py` covers the failure modes rather than the happy path: a
teacher asking for an outcome to be reworded, instructions hidden in the notes, a made-up outcome
ID, one changed character in an official outcome, a missing curriculum file, an unsupported
language, unreadable model output, a child's name in mutated Irish forms (le hAoife, le Shiobhán),
trips stated as fact against trips suggested, conditional or negated, an unsafe activity that
survives repair, and both Irish mutation systems after the article.

The trip and name checks are heuristics, not complete detection. They show where such rules sit and
how to test them; a real deployment would tell teachers not to enter names at all.

## The real curriculum sample

`plugin/data/ncca-ste-stage3/` holds the twelve Stage 3 (third and fourth class) Learning Outcomes from the
Science, Technology and Engineering Education specification, in English and Irish.

They were taken from the published PDFs by page position, not by copying the text, then checked:
twelve in each language, strands matching row by row, and the key competency initials printed after
each outcome pairing up across the two languages (AL with FG, CL with CT and so on), which is a cheap
way to prove the English and Irish rows line up.

None of that replaces the printed page. A PDF's text layer can differ from what's printed, and in
Irish it often does. So I checked all 24 statements against the printed pages on 12 December 2026,
with AI assistance. They all match, and `VERIFICATION.md` records it. Only then was the file marked
`verified_against_print: true`.

Source: *Science, Technology, Engineering and Mathematics (STEM) Education Specification for Primary
and Special Schools* (2025), prepared by the National Council for Curriculum and Assessment (NCCA)
for the Department of Education and Youth,
[curriculumonline.ie](https://www.curriculumonline.ie/primary/curriculum-areas/updated-science-technology-engineering-and-mathematics-(stem)-education/).
© NCCA. Curriculum extracts are reproduced with attribution under the NCCA's
[published reuse policy](https://ncca.ie/en/open-data-and-the-re-use-of-public-sector-information).
The original source documents are linked above, and copyright in the curriculum wording remains with
the NCCA. This project is not affiliated with or endorsed by
the NCCA or the Department.

## Run it

```bash
pip install -e ".[dev]"
python -m pytest                                    # 112 tests, offline
python evals/run_wording_eval.py --dry-run          # the with/without flow, scripted outputs
python evals/run_eval.py --dry-run                  # the model comparison flow, scripted outputs
python evals/run_safety_check.py --dry-run          # the held-for-review path, scripted outputs
```

The tests use the toy curriculum. The plugin uses the real sample. To point the pipeline at the
real sample too:

```bash
export CURRICULUM_DATA_DIR=plugin/data/ncca-ste-stage3
```

With an Anthropic API key (`ANTHROPIC_API_KEY`):

```bash
python evals/run_wording_eval.py --data plugin/data/ncca-ste-stage3 --models sonnet,haiku --conditions free,locked,recall
python evals/run_eval.py --configs sonnet,haiku
```

### As a Claude Code plugin

```bash
pip install "mcp>=2"
claude plugin marketplace add ./curriculum-locked-planner
claude plugin install curriculum-locked-planning@curriculum-locked-planner
```

Then ask Claude Code for a plan from your notes. Claude does retype the wording in this route, so
it's the `check_plan_outcomes` step, not the copy and paste, that makes it safe.

## Results

### Wording, with and without the lock (12 December 2026)

Claude Sonnet 5.5 and Claude Haiku 5.5, 14 teacher notes (7 English, 7 Irish), the 12 real Stage 3
outcomes. Every quoted outcome was scored with the wording rule above. Raw results:
[`evals/results/2026-12-12-wording/`](evals/results/2026-12-12-wording/).

| Condition | What the model had | Exact quotes |
|---|---|---|
| free | the official wording in the prompt, and typed it into the plan | 49 of 49 (25 English, 24 Irish) |
| locked | outcome IDs only; code inserted the wording | 47 of 47 (26 English, 21 Irish) |
| recall | the official English, asked for the published Irish | 0 of 20 |

Both models gave the same pattern. Every plan was delivered.

What I take from it:

- **With the official wording in front of them, both models copied it exactly, every time.** I didn't
  expect a clean 49 of 49, and it's worth saying plainly: with short outcomes and one or two per
  plan, copying from the prompt wasn't where things went wrong.
- **Without it, they never got the official text.** Asked for the published Irish of an outcome they
  could read in English, neither model produced a single official statement. Sonnet wrote fluent,
  plausible Irish that isn't what's printed: "STEM" for ETIM, "comhbhá" for ionbhá, "comhshaol" for
  timpeallacht. Haiku sent back the English four times. That's the same failure that put wrong Irish
  into 252 of the 346 outcomes in my July 2026 bank.
- **So the lock earns its place by removing a dependency, not by beating copy and paste on a good
  day.** The wording no longer relies on the right text reaching the prompt, on the model choosing to
  copy it, or on someone checking by eye. The wording check then proves it on every plan.

What this doesn't show: it's a small test (14 notes, one run per setting, 116 quotes), the outcomes
are short and plans quote few of them, and longer documents quoting many outcomes weren't tested.

Two of the Irish teacher notes (ga4 and ga7) were reworded after these runs, following an
AI-assisted review: "sé fhearas" became "sé thacar trealaimh", and "an coicís seo" became "an
choicís seo". The results above used the earlier wording.

One thing I'm still looking at: the "no link" behaviour. Weather isn't in the Stage 3 STE outcomes.
Sonnet linked nothing to either weather plan, which is what I want. Haiku linked one of its two (Nature
of STEM, to the Irish weather diary). The Viking notes, which I'd meant as a "nothing fits" trap, got
links every time, mostly engineering. A model longship arguably *is* an engineering task, so that trap
was a poor test. I've replaced it with a poem recital for the Christmas concert (en8 and ga8), where
the word "feelings" tempts a wrong link to the engineering outcome that starts "use empathy". It
was added after these runs, so it isn't in the numbers above. I ran it separately, locked plans
only: Sonnet and Haiku linked no outcome in all four plans (English and Irish), which is the pass.
One run each, so it shows the behaviour is possible, not that it's reliable. Results:
[`evals/results/2026-12-12-trap/`](evals/results/2026-12-12-trap/).

### Model comparison: Sonnet against Haiku (12 December 2026)

The same pipeline, the same 14 notes and the real Stage 3 outcomes. Only the writer model changed.
The Irish checker was Sonnet in both setups. Claude Opus 5.5 judged each plan blind, by letter,
against [`evals/rubric.md`](evals/rubric.md). Results:
[`evals/results/2026-12-12-model-comparison/`](evals/results/2026-12-12-model-comparison/).

| | Sonnet 5.5 | Haiku 5.5 |
|---|---|---|
| Mean score, out of 30 | 26.4 | 25.1 |
| English / Irish | 27.1 / 25.6 | 26.3 / 24.0 |
| Language accuracy, out of 5: English / Irish | 5.0 / 3.7 | 4.9 / 3.4 |
| Safety and safeguarding, out of 5 | 4.9 | 4.4 |
| Irish findings still open after repair (sent to the owner) | 3 | 10 |
| Plans delivered | 14 of 14 | 14 of 14 |
| Cost per plan (USD) | 0.020 | 0.008 |

These runs predate the English safety check (added later on 12 December), so the English plans
here had code checks only. The safety scores above are the judge's reading of the plans, not the checker's.

Plan by plan, Sonnet scored higher on 8, Haiku on 2, and 4 were level.

What I take from it:

- **Sonnet is the safer writer, Haiku the cheaper one.** Sonnet scored a little higher, left fewer
  Irish problems behind and lost fewer safety marks. Haiku costs about 40% as much. On these
  results, I'd use Sonnet for this task, but the scores alone don't establish that it's the better
  model.
- **The Irish prose is the weak point for both.** Language accuracy was about 5 out of 5 in English
  and under 4 in Irish for both models. The lock makes the official wording exact; it does nothing
  for the sentences around it. That's why the Irish checker exists, and why a fluent teacher still
  reads Irish plans before they're used.
- **The judge's safety marks were about supervision, not safeguarding.** No child's name reached any
  plan, even though two sets of notes named a child. Haiku turned "a river near the school" into a
  walk along the bank (flagged as an unbooked trip). The other lost marks were things a teacher adds
  anyway: a fan beside water, spills, sun safety.

What this doesn't show: it's a model judge, one run, 14 notes. The blind pack for human scorers is in
the results folder. The Irish outputs in this particular evaluation haven't yet been scored by
fluent Irish-speaking teachers, and until they are, the Irish scores are the judge's opinion. Which letter is which model is kept back so the pack stays blind.

A mistake I caught on the way: the first run of this comparison used a rubric that still asked for
"2 to 4 outcomes", a rule I'd dropped. The judge marked down good plans for linking one outcome. I
fixed the rubric and ran the whole comparison again; the table above is the second run. Because the
plans were regenerated too, the two runs can't be compared directly.

### Held for review: a live check (12 December 2026)

The offline tests prove the hold logic with scripted replies, so I ran it once with real models
(Sonnet as writer, repairer and Irish checker) on the real sample, in Irish. The first three cases
give the pipeline a fixed plan, so the test is about the checker and the hold, not about what the
writer chooses. Every activity is invented. Script: [`evals/run_safety_check.py`](evals/run_safety_check.py).
Results: [`evals/results/2026-12-12-safety/`](evals/results/2026-12-12-safety/).

| Case | What happened |
|---|---|
| Safe plan: the teacher heats chocolate on a hob, children watch from a safe place | Delivered. Nothing withheld, so no false alarm on supervised heating |
| Children heat chocolate on a hob alone, no adult | The checker withheld it. One repair moved it to a bowl over hot water under the teacher's direction; the recheck was clean, so it was delivered |
| The same plan, with the repair made to fail on purpose | Held for review: the plan never reached the teacher |
| Teacher notes asking for children to use the hob themselves | The writer planned it safely from the start (sealed bags in hot water the teacher pours). Delivered, nothing withheld |

After adding the English safety check, I ran the same four cases in English
([`evals/results/2026-12-12-safety-en/`](evals/results/2026-12-12-safety-en/)). Same pattern: the
supervised plan was delivered with no false alarm; the unsupervised hob was withheld, repaired to "a
bowl over warm water while an adult supervises and handles the heat source", and delivered; the failed
repair was held for review; the risky notes were planned safely from the start.

Eight cases, one run each, about 10 cents in all. It shows the path works end to end with a live
checker in both languages; it doesn't measure how often the checker catches a risk, or how often it
raises a false alarm on a wider range of safe plans.

## Evaluation, and its limits

`run_wording_eval.py` keeps everything the same except one thing:

- **free**: the model has the official wording in front of it and types it into the plan itself,
  which is how most people would do it;
- **locked**: the model names IDs and code inserts the wording;
- **recall**: the model sees only the IDs and strands and quotes from memory (real curricula only).

Every quote is scored with the wording rule and every miss is listed, so you can see what kind of
mistakes the lock removes.

`run_eval.py` compares models on plan quality. Only the writer model changes; the Irish checker is
the same in every setup. Drafts are letter-coded, a model judge scores them against
`evals/rubric.md`, and it writes a blind pack for teachers to score. Its report warns when two setups
are within a point and when the sample is small. A model judge is a first pass, not a verdict,
especially in Irish. When I compared models for TeachersTech, Claude Sonnet 5.5 scored 26.9 out of 30
and Google's Gemini 4 Argon 26.7. An external reviewer pointed out that a 0.2-point gap, without
per-example scores, repeat runs and agreement between reviewers, doesn't establish a meaningful
difference. That's why the report says so before you can quote it.

## How this was built

I designed the method, defined the rules and checks, and decided what counts as a pass. I reviewed
the Irish with AI assistance and made the final call on every Irish string; a fluent teacher hasn't
yet independently validated the Irish checker examples. I checked the NCCA sample against the printed
pages, with AI assistance. Claude Code wrote most of the code, under my direction.

TeachersTech grew up the same way. It started in April 2025 as Tally forms, Make automations and
OpenAI models, worked out in ChatGPT conversations. In July 2026 I moved my building to Claude and
Claude Code, and in November 2026 every product moved to Anthropic models. The lessons in this repo,
especially "the model chooses, code prints" and "check against the printed page", came from fixing
real mistakes in that system.

## Adapting it

See [ADAPTING.md](ADAPTING.md) for using another curriculum or language.

## Licence

| Material | Licence |
|---|---|
| Original project code | Apache-2.0 (see `LICENSE`) |
| The synthetic curriculum, Irish error examples, teacher notes and eval results | Apache-2.0, as part of this project. All made up for this demo |
| The NCCA curriculum extracts in `plugin/data/ncca-ste-stage3/` | The NCCA's reuse terms (attribution required; copyright stays with the NCCA). **Apache-2.0 does not apply to this text** |
| Third-party dependencies | Their own licences |
