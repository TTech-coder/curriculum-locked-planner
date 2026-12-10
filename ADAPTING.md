# Adapting this for another curriculum or language

The method doesn't depend on Irish or on science. It needs four things.

## 1. A verified source for the official text

Replace `plugin/data/curriculum.json` with your curriculum: an ID, a strand and the official
wording in each language. **Verify it against the printed or published source, character by
character.** Text extracted from a PDF is often not what the page shows, especially with accents,
ligatures and line breaks. Put that check in before you trust anything downstream of it.

Add your language codes to `languages`, and labels for them in `src/locked_planner/render.py`.

For a real curriculum, record where each statement came from so anyone can check it. Any extra
field on an outcome is kept (in `Outcome.meta`) and ignored by the method, for example:

```json
"source": {"title": "...", "url": "...", "licence": "..."},
"verified_against_print": false,
"outcomes": [
  {"id": "...", "strand": "...", "stage": "3", "element": "...",
   "text": {"en": "...", "ga": "..."}, "page": {"en": 17, "ga": 18}}
]
```

Set `verified_against_print` to true only after a person has checked every statement against the
printed page. The wording eval prints it in every report. Point the code at your data with
`CURRICULUM_DATA_DIR=path/to/folder`.

## 2. A rule for what the model may and may not write

Here the model may write learning experiences and may not write outcome wording. Decide the same
split for your setting: official names, assessment criteria and safety guidance usually belong on
the "inserted by code" side.

## 3. Real errors, as before-and-after pairs

Replace `plugin/data/error_pairs.json` with errors you have actually seen in your language, each
with the correction, a short reason and a severity. Include correct sentences the checker must
*not* flag. Grow it every time a new kind of error turns up: each real error becomes a permanent
example and, ideally, a test. Keep `reference/irish-error-patterns.md` (renamed for your language)
in step; a test checks this.

Set the severity tiers with native or fluent speakers who teach. The line between "halt" and
"review" is a professional judgement, not a model's.

## 4. A blind evaluation with humans in it

Write 10 to 20 realistic teacher notes for `evals/inputs/`, including traps (a child's name, a
nearby place, a topic where your language is weak). Run the harness, then have fluent teachers
score the blind pack and compare their scores with the model judge's before trusting a ranking.

## Languages beyond English and Irish

`checks.check_english_leak` assumes Irish. For another language, swap in a short list of English
function words that shouldn't appear, or a check suited to your script.
