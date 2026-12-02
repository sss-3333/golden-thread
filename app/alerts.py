import json
import os
from itertools import islice
from pathlib import Path
import requests
from neo4j import GraphDatabase
from score import key

HEADERS = {"User-Agent": os.environ["SEC_USER_AGENT"]}
SUBJECT = os.environ.get("SUBJECT", "semis")
COMPANIES = json.loads(Path(f"data/{SUBJECT}/companies.json").read_text())
SAVE = """
MATCH (c:Company {id: $company})
MERGE (e:Event {url: $url})
SET e.date = $date, e.items = $items
MERGE (c)-[:FILED]->(e)
"""


def recent_8ks(cik):
    url = f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json"
    recent = requests.get(url, headers=HEADERS).json()["filings"]["recent"]
    for i, form in enumerate(recent["form"]):
        if form in ("8-K", "6-K"):  # 6-K: current reports from foreign filers
            accession = recent["accessionNumber"][i].replace("-", "")
            yield {
                "date": recent["filingDate"][i],
                "items": recent["items"][i],
                "url": f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession}/{recent['primaryDocument'][i]}",
            }


driver = GraphDatabase.driver(
    os.environ["NEO4J_URI"],
    auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"]),
)
saved = 0
with driver.session() as session:
    for path in sorted(Path(f"data/{SUBJECT}/verified").glob("*.json")):
        name = COMPANIES[path.stem]
        company = key({"counterparty": name, "relationship": ""})[0]
        for event in islice(recent_8ks(path.stem), 5):
            session.run(SAVE, company=company, **event)
            saved += 1
print(f"Saved {saved} events")