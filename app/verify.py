import json
import os
from pathlib import Path

SUBJECT = os.environ.get("SUBJECT", "semis")

REQUIRED = ("company", "counterparty", "relationship", "quote")
REPLACEMENTS = {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"'}


def normalise(text):
    for curly, straight in REPLACEMENTS.items():
        text = text.replace(curly, straight)
    return " ".join(text.split())


def verify(cik):
    filing = normalise(Path(f"data/{SUBJECT}/filings/{cik}.txt").read_text())
    extracted = json.loads(Path(f"data/{SUBJECT}/extracted/{cik}.json").read_text())
    # A row missing a required field (the model sometimes drops one) is rejected, not a crash.
    complete = [r for r in extracted if all(isinstance(r.get(f), str) for f in REQUIRED)]
    verified = [r for r in complete if normalise(r["quote"]) in filing and r["counterparty"].lower() != r["company"].lower()]
    rejected = [r for r in extracted if r not in verified]
    return verified, rejected


if __name__ == "__main__":
    for path in sorted(Path(f"data/{SUBJECT}/extracted").glob("*.json")):
        cik = path.stem
        verified, rejected = verify(cik)
        out = Path(f"data/{SUBJECT}/verified/{cik}.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(verified, indent=2))
        print(f"{cik}: {len(verified)} verified, {len(rejected)} rejected")
        for r in rejected:
            missing = [f for f in REQUIRED if not isinstance(r.get(f), str)]
            print(f"  REJECTED (missing {', '.join(missing)}): {r}" if missing else f"  REJECTED {r['counterparty']}: {r['quote'][:100]}")