import json
import sys
from pathlib import Path
from statistics import median

SUBJECTS = ("semis", "metals")
CONFIG = json.loads(Path("app/config.json").read_text())
BAR, RUNS, MARGIN = CONFIG["publish_precision"], CONFIG["gate_runs"], CONFIG["gate_margin"]

failed = False
print(f"Each subject is extracted {RUNS} times. It passes if the median precision and recall are each "
      f"at least the baseline minus {MARGIN * 100:.0f} percentage points.\n")
print("| Subject | Precision per run | Median precision | Recall per run | Median recall | Gate | Graph |")
print("|---|---|---|---|---|---|---|")
for subject in SUBJECTS:
    baseline = json.loads(Path(f"results/{subject}/baseline.json").read_text())
    runs = [json.loads(Path(f"data/{subject}/runs/score_{i}.json").read_text()) for i in range(1, RUNS + 1)]
    medians = {m: median(r[m] for r in runs) for m in ("precision", "recall")}
    passed = all(medians[m] >= baseline[m] - MARGIN - 1e-9 for m in medians)
    failed = failed or not passed
    # Same rule as load.py: the AI's output is published only if the baseline precision clears the bar.
    graph = "published" if baseline["precision"] >= BAR else "blocked from publishing (answer keys shown)"
    cells = []
    for m in ("precision", "recall"):
        cells += [", ".join(f"{r[m]:.0%}" for r in runs), f"{medians[m]:.0%} (baseline {baseline[m]:.0%})"]
    print(f"| {subject} | {' | '.join(cells)} | {'PASS' if passed else 'FAIL'} | {graph} |")

sys.exit(1 if failed else 0)
