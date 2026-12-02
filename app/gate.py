import json
import os
import sys
from pathlib import Path

SUBJECT = os.environ.get("SUBJECT", "semis")
baseline = json.loads(Path(f"results/{SUBJECT}/baseline.json").read_text())
current = json.loads(Path(f"data/{SUBJECT}/score.json").read_text())

failed = False
for metric in ("precision", "recall"):
    passed = current[metric] >= baseline[metric]
    failed = failed or not passed
    print(f"{'PASS' if passed else 'FAIL'} {metric}: {current[metric]:.0%} (baseline {baseline[metric]:.0%})")
print(f"duplicates: {current['duplicates']} (baseline {baseline['duplicates']})")

sys.exit(1 if failed else 0)