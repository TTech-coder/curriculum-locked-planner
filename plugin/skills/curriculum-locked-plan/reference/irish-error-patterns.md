# Irish error patterns (made-up examples)

These examples were written for this demo to show the method. They are not from any real product
or teacher. The same pairs, with severity labels, are in `plugin/data/error_pairs.json`, which the
pipeline's meaning check uses. A test keeps the two files in step.

Worked before-and-after pairs teach a checker far more than an instruction such as "do not invent
words". Correct sentences are included too, because a checker that flags good Irish (including
dialect forms) costs teachers time and trust.

| Pattern | Wrong | Right | Severity |
|---|---|---|---|
| invented_word | Déanfaidh na páistí fliuchtástáil ar na hábhair. | Déanfaidh na páistí tástáil ar na hábhair le huisce. | flag |
| meaning_reversed | Déanfaidh na páistí ciorcad a bhriseadh. | Déanfaidh na páistí ciorcad a thógáil. | repair |
| english_leak | Ceanglóidh na páistí an battery leis an mbolgán. | Ceanglóidh na páistí an ceallra leis an mbolgán. | flag |
| mutation | Cuirfidh na páistí na hábhair ar an bord. | Cuirfidh na páistí na hábhair ar an mbord. | flag |
| safety | Osclóidh na páistí an ceallra chun féachaint taobh istigh de. | Breathnóidh na páistí ar an gceallra, ach ní osclóidh siad é. | repair |
| false_alarm_trap | (none: correct Irish) | Déanfaidh na páistí breathnuithe ar an aimsir gach lá. | clean |
| dialect_trap | (none: correct Irish) | Cuirfidh na páistí na hábhair ar an bhord. | clean |

## Severity

- **repair**: changes the meaning, reverses an instruction, creates a safety or safeguarding risk,
  or is nonsense. Fix it before the plan goes out.
- **flag**: a real error that does not change what children are asked to do. Mention it.
- **clean**: correct Irish. Do not flag it: strictness has a cost too.
