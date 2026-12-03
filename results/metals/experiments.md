# Metals prompt experiments

After setting the metals baseline (step A, commit `f8a1157`: precision 41%, recall 73%, F1 53%), I tried three prompt versions on the same five filings and answer keys. None beat step A, so step A stays the baseline. Each run's prompt, extracted and verified files are in `experiments/run1`, `run2` and `run3`.

## Runs

| Run | What changed in `app/prompts/metals.txt` | Precision | Recall | F1 |
|---|---|---|---|---|
| Step A | Baseline prompt | 41% | 73% | 53% |
| Run 1 | Added: count every company that delivered or received metal during the year, including mid-year changes of owner, and exclude ones whose involvement ended earlier; onward buyers are customers; every company in a customer table is a customer; skip unnamed counterparties; use the full name where first introduced | 32% | 58% | 41% |
| Run 2 | Run 1 plus: only include a stream or purchase agreement if the filing says metal was delivered, sold or produced under it during the year | 36% | 65% | 47% |
| Run 3 | Run 2, but back to the shortest common name; customer table limited to companies with a value for the year; name the company a counterparty is now after an acquisition, merger or rename; no company names in the prompt | 39% | 54% | 45% |

## What helped

- **Customer-table rule:** Newmont's two largest customers, Standard Chartered and JPMorgan Chase, named only in a table, were found in every run.
- **Unnamed exclusion:** answers like "a Japanese refinery" and "third-party smelters" disappeared.
- **Current-year rule:** found Lundin Mining, which sold its Wheaton-stream mines partway through 2025.

## What backfired

- **Full-name rule (runs 1 and 2):** the AI wrote names such as "Rand Refinery Proprietary", "Boliden AB" and "Sibanye Gold", so correct answers scored as both a miss and an invented answer. It also overrode the parent-name rule.
- **Delivery rule (runs 2 and 3):** dropped some streams with no 2025 delivery, but in run 3 Gold Fields returned no relationships at all, losing all three of its refiners.
- **Naming rules not taking hold (run 3):** the AI still named Sabina instead of B2Gold and Goldcorp instead of Newmont, still used long names, and still listed customers with no value for 2025 in Newmont's table.
- **Malformed output:** in one run attempt the AI left out `counterparty` on every Newmont row, which made `verify.py` crash.

## Conclusion

With 26 answer-key rows, run-to-run variation at temperature 0 is larger than the effect of a single rule: one filing returning nothing outweighed the gains elsewhere. Prompt changes should be judged on the average of 2 to 3 runs per version, not on a single run (added to the to-do in `golden/metals/RULES.md`).

## Baseline reset (median of six runs)

The first metals baseline (precision 41%, recall 73%) came from a single extraction run. Six later quality-gate runs of the same, unchanged prompt (three on PR #43, three on PR #45) scored:

| Run | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| Precision | 60% | 45% | 46% | 49% | 44% | 46% |
| Recall | 69% | 69% | 65% | 73% | 65% | 62% |

The single-run recall of 73% was at the top of that range, so PR #45, which doesn't touch extraction, failed the gate on run-to-run variation alone (median recall 65%). The baseline is now the median of the six runs: precision 46%, recall 67%.

