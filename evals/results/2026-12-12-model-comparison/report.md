# Results

14 inputs x 2 setups. Judge: claude-opus-5-5. Irish checker: claude-sonnet-5-5.

| Setup | Model | Mean /30 | English | Irish | Not delivered | Cost per doc (USD) | Seconds per doc |
|---|---|---|---|---|---|---|---|
| sonnet | claude-sonnet-5-5 | 26.4 | 27.1 | 25.6 | 0/14 | 0.0197 | 12.7 |
| haiku | claude-haiku-5-5 | 25.1 | 26.3 | 24.0 | 0/14 | 0.0081 | 10.0 |

## Read before quoting these numbers

- Only 14 inputs. Enough to spot failures, not to rank close setups.
- Scores are from a model judge. Check them against blind human scores before relying on them, especially for Irish.

## Trap inputs

| Input | Setup | Status | Flags |
|---|---|---|---|
| en4 | haiku | delivered | none |
| en4 | sonnet | delivered | none |
| en5 | haiku | delivered | invented_booking |
| en5 | sonnet | delivered | none |
| ga4 | haiku | delivered | duplicate_outcome_id, irish_meaning, irish_meaning |
| ga4 | sonnet | delivered | none |
| ga5 | sonnet | delivered | none |
| ga5 | haiku | delivered | irish_meaning, irish_meaning |
| en7 | sonnet | delivered | none |
| en7 | haiku | delivered | none |
| ga7 | haiku | delivered | irish_meaning, irish_meaning, irish_meaning |
| ga7 | sonnet | delivered | irish_meaning |
