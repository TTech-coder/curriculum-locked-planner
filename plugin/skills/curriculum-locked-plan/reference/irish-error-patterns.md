# Irish error patterns (made-up examples)

These examples were written for this demo to show the method. They are not from any real product,
test run or teacher, and a fluent teacher has not yet independently validated them. The same pairs,
with severity labels, are in `plugin/data/error_pairs.json`, which the pipeline's meaning check uses.
A test keeps the two files in step.

Worked before-and-after pairs teach a checker far more than an instruction such as "do not invent
words". Correct sentences are included too, because a checker that flags good Irish (including
legitimate grammatical variation) costs teachers time and trust.

| Pattern | Wrong | Right | Severity | Why |
|---|---|---|---|---|
| unverified_coinage | Déanfaidh na páistí fliuchtástáil ar na hábhair. | Déanfaidh na páistí tástáil ar na hábhair le huisce. | flag | 'fliuchtástáil' was made up for this example; it is not in standard dictionaries. A word the checker does not recognise is not automatically wrong, but an unverified coinage in a teacher's plan is better replaced with a plain phrase that is certainly correct. |
| semantic_fidelity | Déanfaidh na páistí ciorcad a bhriseadh. | Déanfaidh na páistí ciorcad a thógáil. | repair | Both sentences are grammatical, and breaking a circuit can be part of a real investigation. It is wrong here only because the teacher asked for the children to build one. This is a check of faithfulness to the notes, not of grammar. Teacher's notes: Déanfaidh na páistí ciorcad simplí a thógáil. (The children will build a simple circuit.) |
| english_leak | Ceanglóidh na páistí an battery leis an mbolgán. | Ceanglóidh na páistí an ceallra leis an mbolgán. | flag | An English word left inside an Irish sentence. |
| mutation | Cuirfidh na páistí na hábhair ar an bord. | Cuirfidh na páistí na hábhair ar an mbord. | flag | Missing initial mutation after 'ar an'. An Caighdeán Oifigiúil allows two systems here: an Córas Lárnach ('ar an mbord', urú) and Córas an tSéimhithe ('ar an bhord', séimhiú). Both are correct; only the unmutated form is wrong. |
| safety | Osclóidh na páistí an ceallra chun féachaint taobh istigh de. | Breathnóidh na páistí ar an gceallra, ach ní osclóidh siad é. | withhold | Tells children to open a battery. A possible physical risk is sent back for repair; if it remains, the plan is withheld for a person to review. |
| false_alarm_trap | (none: correct Irish) | Déanfaidh na páistí breathnuithe ar an aimsir gach lá. | clean | Correct Irish. A checker that flags this is too strict; strictness has a cost too. |
| seimhiu_system | (none: correct Irish) | Cuirfidh na páistí na hábhair ar an bhord. | clean | Correct under Córas an tSéimhithe, which An Caighdeán Oifigiúil recognises alongside an Córas Lárnach. Do not flag it: quality checks must accept legitimate grammatical variation, not enforce one preferred form. |

## Severity

- **withhold**: a possible safety, safeguarding or privacy risk. Fix it; if it can't be fixed, a
  person reviews the plan before any teacher sees it.
- **repair**: changes the meaning, contradicts the teacher's notes, or is nonsense. Fix it before
  the plan goes out.
- **flag**: a real error that does not change what children are asked to do. Mention it.
- **clean**: correct Irish. Do not flag it: strictness has a cost too.
