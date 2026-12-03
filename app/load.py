import json
import os
import re
import sys
from functools import cache
from pathlib import Path

import requests

from neo4j import GraphDatabase

from score import SUBJECT, key

QUERY = """
MERGE (s:Company {id: $supplier_id}) ON CREATE SET s.name = $supplier
MERGE (b:Company {id: $buyer_id}) ON CREATE SET b.name = $buyer
MERGE (s)-[r:SUPPLIES {subject: $subject, reported_by: $reported_by}]->(b)
SET r.quote = $quote, r.source = $source, r.form = $form,
    r.metals_mentioned = $metals_mentioned
REMOVE r.found_by
"""
# A filing always wins: when the Web investigator also found this link, the filing's quote and "Filing" label are kept.
# Relationships loaded before subjects existed are semis; label them so the subject-aware MERGE doesn't duplicate them.
BACKFILL = "MATCH ()-[r:SUPPLIES]->() WHERE r.subject IS NULL SET r.subject = 'semis'"
METALS = re.compile(r"\b(gold|silver|platinum|palladium|rhodium|pgms?|cobalt|copper|zinc|nickel|dor[ée])\b", re.I)
ALIASES = {"pgm": ["platinum", "palladium"], "pgms": ["platinum", "palladium"], "doré": ["gold"], "dore": ["gold"]}


def metals_mentioned(quote):
    found = set()
    for m in METALS.findall(quote):
        found.update(ALIASES.get(m.lower(), [m.lower()]))
    return sorted(found)


@cache
def form(source):
    # The form type is in the filing's index headers, in the same accession folder as the document.
    folder = source.rsplit("/", 1)[0]
    accession = folder.rsplit("/", 1)[1]
    dashed = f"{accession[:10]}-{accession[10:12]}-{accession[12:]}"
    headers = requests.get(f"{folder}/{dashed}-index-headers.html",
                           headers={"User-Agent": os.environ["SEC_USER_AGENT"]}).text
    return re.search(r"CONFORMED SUBMISSION TYPE:\s*(\S+)", headers).group(1)


def source_folder(subject):
    # Publish the AI's output only if this subject's baseline precision clears the bar; otherwise show the answer keys.
    bar = json.loads(Path("app/config.json").read_text())["publish_precision"]
    precision = json.loads(Path(f"results/{subject}/baseline.json").read_text())["precision"]
    if precision >= bar:
        return f"data/{subject}/verified", f"baseline precision {precision:.0%} is at least {bar:.0%}"
    return f"golden/{subject}", f"baseline precision {precision:.0%} is below {bar:.0%}"


def company_id(name):
    return key({"counterparty": name, "relationship": ""})[0]


def source_url(cik):
    first_line = Path(f"data/{SUBJECT}/filings/{cik}.txt").read_text().splitlines()[0]
    return first_line.removeprefix("SOURCE: ")


if __name__ == "__main__":
    if "--publishes" in sys.argv:
        # Exit 0 if this subject's AI output is published, 1 if the answer keys are shown instead.
        folder, reason = source_folder(SUBJECT)
        print(f"{SUBJECT}: {'published' if folder.startswith('data/') else 'blocked'} because {reason}")
        sys.exit(0 if folder.startswith("data/") else 1)
    driver = GraphDatabase.driver(
        os.environ["NEO4J_URI"], auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"])
    )
    count = 0
    with driver.session() as session:
        if SUBJECT == "semis":
            session.run(BACKFILL)
        folder, reason = source_folder(SUBJECT)
        print(f"{SUBJECT}: loading {folder} because {reason}")
        for path in sorted(Path(folder).glob("*.json")):
            source = source_url(path.stem)
            for r in json.loads(path.read_text()):
                if r["relationship"] == "supplier":
                    supplier, buyer = r["counterparty"], r["company"]
                else:
                    supplier, buyer = r["company"], r["counterparty"]
                session.run(
                    QUERY,
                    supplier=supplier, supplier_id=company_id(supplier),
                    buyer=buyer, buyer_id=company_id(buyer),
                    quote=r["quote"], source=source, reported_by=r["company"],
                    subject=SUBJECT, form=form(source),
                    # An answer-key row may carry a "metals" list taken from elsewhere in the filing; otherwise use the quote.
                    metals_mentioned=(r.get("metals") or metals_mentioned(r["quote"])) if SUBJECT == "metals" else None,
                )
                count += 1
    driver.close()
    print(f"Loaded {count} relationships")