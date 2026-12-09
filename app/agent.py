import json
import os
from itertools import islice
from pathlib import Path
import requests
from bs4 import BeautifulSoup
from neo4j import GraphDatabase
from fetch import exhibits
from provenance import stamp
from score import key
from verify import normalise

HEADERS = {"User-Agent": os.environ["SEC_USER_AGENT"]}
SUBJECT = os.environ.get("SUBJECT", "semis")
COMPANIES = json.loads(Path(f"data/{SUBJECT}/companies.json").read_text())
WHO = stamp("alerts")  # who saved every event in this run
# Summaries call Azure OpenAI, so they are opt-in: the hourly CronJob has an Azure identity but leaves them off for semis.
SUMMARISE = os.environ.get("SUMMARISE") == "1"
TYPES = ["results", "production update", "agreement", "acquisition or sale", "other"]
# A filing with no more text than its cover page has nothing to summarise.
MIN_TEXT = 2000
# Summaries are kept in the repo, so a rebuilt graph never pays for them again.
EVENTS = Path(f"data/{SUBJECT}/events.json")
SUMMARY_FIELDS = ("type", "summary", "quote", "summary_status", "quote_source", "model")
SAVE = """
MERGE (c:Company {id: $company}) ON CREATE SET c.name = $name
MERGE (e:Event {url: $url})
SET e.date = $date, e.items = $items, e.form = $form, e.subject = $subject,
    e.produced_by = $produced_by, e.identity = $identity, e.commit = $commit
MERGE (c)-[:FILED]->(e)
"""
# In the cluster, new summaries can't be written back to the repo, so the graph also records what's done.
DONE = "MATCH (e:Event {url: $url}) RETURN e.summary_status IS NOT NULL AS done"
SUMMARY = """
MATCH (e:Event {url: $url})
SET e.summary = $summary, e.quote = $quote, e.type = $type, e.summary_status = $summary_status,
    e.quote_source = $quote_source, e.model = $model
"""
PROMPT = """This is an SEC {form} filed by {company}. In JSON only, reply with:
{{"type": one of {types}, "summary": one plain-English sentence saying what the filing announces, "quote": one sentence copied exactly, word for word, from the text that supports the summary}}

Text:
{text}"""


def filing_documents(url):
    # The substance of an 8-K is usually in its exhibit 99.1/99.2 press release, not the cover document.
    documents = {}
    for doc in [url, *exhibits(url)]:
        soup = BeautifulSoup(requests.get(doc, headers=HEADERS).text, "html.parser")
        for hidden in soup.find_all("ix:header"):
            hidden.decompose()
        documents[doc] = " ".join(soup.get_text(" ").split())
    return documents


def quote_source(documents, quote):
    # The document that holds the quote, so the site can link to the exact line.
    return next((doc for doc, text in documents.items() if normalise(quote) in normalise(text)), None)


def summarise(company, event):
    documents = filing_documents(event["url"])
    text = "\n\n".join(documents.values())
    none = {"summary": None, "quote": None, "type": None, "quote_source": None, "model": None}
    if len(text) < MIN_TEXT:
        return {**none, "summary_status": "no text"}
    from azure.identity import DefaultAzureCredential, get_bearer_token_provider
    from openai import AzureOpenAI
    config = json.loads(Path("app/config.json").read_text())
    client = AzureOpenAI(
        azure_endpoint=config["endpoint"], api_version=config["api_version"], max_retries=5,
        azure_ad_token_provider=get_bearer_token_provider(DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default"),
    )
    prompt = PROMPT.format(form=event["form"], company=company, types=TYPES, text=text[:60000])
    response = client.chat.completions.create(
        model=os.environ.get("DEPLOYMENT", config["deployment"]), temperature=0,
        messages=[{"role": "user", "content": prompt}],
    )
    reply = response.choices[0].message.content.strip().removeprefix("```json").removesuffix("```")
    try:
        result = json.loads(reply, strict=False)
    except ValueError:
        result = {}
    # Same check as verify.py: a summary only counts if its quote is really in the filing.
    source = quote_source(documents, result["quote"]) if result.get("summary") and result.get("quote") else None
    if source:
        return {"summary": result["summary"], "quote": result["quote"], "quote_source": source,
                "type": result["type"] if result["type"] in TYPES else "other", "summary_status": "passed",
                "model": response.model}
    return {**none, "summary_status": "failed", "model": response.model}


def recent_8ks(cik):
    url = f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json"
    recent = requests.get(url, headers=HEADERS).json()["filings"]["recent"]
    for i, form in enumerate(recent["form"]):
        if form == "8-K":
            accession = recent["accessionNumber"][i].replace("-", "")
            yield {
                "date": recent["filingDate"][i],
                "form": form,
                "items": recent["items"][i],
                "url": f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession}/{recent['primaryDocument'][i]}",
            }


driver = GraphDatabase.driver(
    os.environ["NEO4J_URI"],
    auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"]),
)
saved = 0
events = json.loads(EVENTS.read_text()) if EVENTS.exists() else {}
with driver.session() as session:
    for path in sorted(Path(f"data/{SUBJECT}/verified").glob("*.json")):
        name = COMPANIES[path.stem]
        name = name if isinstance(name, str) else name["name"]
        company = key({"counterparty": name, "relationship": ""})[0]
        for event in islice(recent_8ks(path.stem), 5):
            session.run(SAVE, company=company, name=name, subject=SUBJECT, **event, **WHO)
            saved += 1
            url = event["url"]
            if SUMMARISE and url not in events and not session.run(DONE, url=url).single()["done"]:
                result = summarise(name, event)
                events[url] = {"company": name, "date": event["date"], "form": event["form"], "items": event["items"], **result}
                print(f"{name} {event['date']} {event['form']}: summary {result['summary_status']}")
            if url in events:
                session.run(SUMMARY, url=url, **{k: events[url].get(k) for k in SUMMARY_FIELDS})
if SUMMARISE:
    EVENTS.write_text(json.dumps(events, indent=2, ensure_ascii=False) + "\n")
print(f"Saved {saved} events")