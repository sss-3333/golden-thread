"""Build the public JSON feed of published findings from repo files (no Neo4j, no Azure OpenAI)."""
import json
from datetime import datetime, timezone
from pathlib import Path

from load import metals_mentioned, source_folder

SUBJECTS = ("semis", "metals")
OUT = Path("out/feed/v1")


def relationships(subject):
    folder, _ = source_folder(subject)
    evidence = "ai, gated" if folder.startswith("data/") else "answer key"
    forms = json.loads(Path(f"data/{subject}/forms.json").read_text())
    rows = []
    for path in sorted(Path(folder).glob("*.json")):
        link = Path(f"data/{subject}/filings/{path.stem}.txt").read_text().splitlines()[0].removeprefix("SOURCE: ")
        for r in json.loads(path.read_text()):
            # Arrows follow the goods: supplier to buyer, as in the graph.
            supplier, buyer = (r["counterparty"], r["company"]) if r["relationship"] == "supplier" else (r["company"], r["counterparty"])
            row = {"from": supplier, "to": buyer, "reported_by": r["company"], "quote": r["quote"],
                   "link": link, "form": forms[path.stem], "evidence": evidence}
            if subject == "metals":
                row["metals"] = r.get("metals") or metals_mentioned(r["quote"])
            rows.append(row)
    return rows


def events(subject):
    path = Path(f"data/{subject}/events.json")
    if not path.exists():
        return []
    found = json.loads(path.read_text())
    passed = [{"company": e["company"], "date": e["date"], "form": e["form"], "type": e["type"],
               "summary": e["summary"], "quote": e["quote"], "link": e.get("quote_source") or url}
              for url, e in found.items() if e["summary_status"] == "passed"]
    return sorted(passed, key=lambda e: e["date"], reverse=True)


if __name__ == "__main__":
    now = datetime.now(timezone.utc)
    for subject in SUBJECTS:
        feed = {"schema_version": 1, "generated_at": now.isoformat(timespec="seconds"), "subject": subject,
                "relationships": relationships(subject), "events": events(subject)}
        text = json.dumps(feed, indent=2, ensure_ascii=False) + "\n"
        folder = OUT / subject
        folder.mkdir(parents=True, exist_ok=True)
        for name in ("latest.json", f"{now:%Y-%m-%d}.json"):
            (folder / name).write_text(text)
        print(f"{subject}: {len(feed['relationships'])} relationships, {len(feed['events'])} events, {len(text.encode()):,} bytes")
