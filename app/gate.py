import json
import sys
from pathlib import Path

SUBJECTS = ("semis", "metals")
BAR = json.loads(Path("app/config.json").read_text())["publish_precision"]

failed = False
print("| Subject | Precision | Recall | Gate | Graph |")
print("|---|---|---|---|---|")
for subject in SUBJECTS:
    baseline = json.loads(Path(f"results/{subject}/baseline.json").read_text())
    current = json.loads(Path(f"data/{subject}/score.json").read_text())
    passed = all(current[m] >= baseline[m] for m in ("precision", "recall"))
    failed = failed or not passed
    # Same rule as load.py: the AI's output is published only if the baseline precision clears the bar.
    graph = "published" if baseline["precision"] >= BAR else "blocked from publishing (answer keys shown)"
    print(f"| {subject} | {current['precision']:.0%} (baseline {baseline['precision']:.0%}) "
          f"| {current['recall']:.0%} (baseline {baseline['recall']:.0%}) | {'PASS' if passed else 'FAIL'} | {graph} |")

sys.exit(1 if failed else 0)
