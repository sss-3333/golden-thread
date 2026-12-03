import json
import os
import re
import sys
from pathlib import Path

import requests
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": os.environ["SEC_USER_AGENT"]}
SUBJECT = os.environ.get("SUBJECT", "semis")
KEYWORDS = {
    "semis": re.compile(r"customer|supplier|sole source|single source|% of (our )?(net |total )?(revenue|sales)", re.I),
    "metals": re.compile(
        r"customer|supplier|off-?take|refiner|smelter|stream|concentrate|sole source|single source"
        r"|\bPMPAs?\b|precious metals? purchase agreements?|refined by|refining agreements?"
        r"|% of (our )?(net |total )?(revenue|sales)|%[^.;]{0,60}\bof (the Company[’']s |our |its )?(net |total )?(revenues?|sales)",
        re.I,
    ),
}[SUBJECT]
ANNUAL = ("10-K", "20-F", "40-F")  # foreign miners file 20-F or 40-F instead of 10-K


def latest_annual(cik):
    url = f"https://data.sec.gov/submissions/CIK{cik:010d}.json"
    data = requests.get(url, headers=HEADERS).json()
    recent = data["filings"]["recent"]
    for i, form in enumerate(recent["form"]):
        if form in ANNUAL:
            accession = recent["accessionNumber"][i].replace("-", "")
            doc = recent["primaryDocument"][i]
            return f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession}/{doc}", form


def exhibits(url):
    # A 40-F's narrative (annual information form, MD&A) is in exhibits 99.1 and 99.2, not the main document
    folder = url.rsplit("/", 1)[0]
    accession = folder.rsplit("/", 1)[1]
    index = f"{folder}/{accession[:10]}-{accession[10:12]}-{accession[12:]}-index.html"
    soup = BeautifulSoup(requests.get(index, headers=HEADERS).text, "html.parser")
    for row in soup.select("table.tableFile tr"):
        cells = [td.get_text(strip=True) for td in row.find_all("td")]
        link = row.find("a", href=True)
        if len(cells) > 3 and cells[3] in ("EX-99.1", "EX-99.2") and link:
            # inline-XBRL documents link through the viewer (/ix?doc=...); the cell text also carries an "iXBRL" suffix
            yield "https://www.sec.gov" + link["href"].removeprefix("/ix?doc=")


CUSTOMER_INTRO = re.compile(r"customers?\b.*(%|revenue|sales)|(%|revenue|sales).*\bcustomers?\b", re.I)


def flatten_customer_tables(soup):
    # Metals only. A customer-concentration table has no sentence naming its customers, so save each one as a
    # single paragraph: the sentence that introduces it, then its rows as plain text, e.g.
    # "Customers with revenue in excess of 10% of total Sales consisted of the following: Standard Chartered $6,009 27%; ..."
    for table in soup.find_all("table"):
        intro = next((e for e in table.find_all_previous(["p", "div"])
                      if not e.find(["p", "div"]) and e.get_text(strip=True)), None)
        if intro is None or table.find_parent("table") or table.find("table"):
            continue
        intro_text = " ".join(intro.get_text(" ").split())
        if len(intro_text) > 300 or not CUSTOMER_INTRO.search(intro_text) or not intro_text.rstrip().endswith(":"):
            continue
        rows = []
        for tr in table.find_all("tr"):
            row = " ".join(" ".join(td.get_text(" ").split()) for td in tr.find_all(["td", "th"])).strip()
            row = re.sub(r"\$ (?=[\d(])", "$", row)
            row = re.sub(r"(\d) %", r"\1%", row)
            row = re.sub(r"\( (\d)", r"(\1", re.sub(r"(\d) \)", r"\1)", row))
            if row:
                rows.append(row)
        if 0 < len(rows) <= 20 and sum(map(len, rows)) <= 3000:
            intro.append(" " + "; ".join(rows))  # the intro block now carries the rows
            intro["data-customer-table"] = "1"
            table.decompose()


SENTENCE_END = re.compile(r"[.!?:;][”\"’)\]]*$")


def merge_wrapped_lines(blocks):
    # Metals only. Some filings (20-F reports converted from PDF) put every printed line in its own block, so
    # sentences are cut mid-way and a line without a keyword is dropped. A line of 100+ characters that doesn't
    # end a sentence continues in the next block; headings, last lines and sentence ends start a new paragraph.
    merged, current = [], ""
    for el in blocks:
        text = " ".join(el.get_text(" ").split())
        if not text:
            continue
        if el.get("data-customer-table"):
            if current:
                merged.append(current)
            merged.append(text)
            current = ""
            continue
        current = f"{current} {text}" if current else text
        if len(text) < 100 or SENTENCE_END.search(text) or len(current) > 6000:
            merged.append(current)
            current = ""
    if current:
        merged.append(current)
    return merged


def relevant_paragraphs(url):
    html = requests.get(url, headers=HEADERS).text
    soup = BeautifulSoup(html, "html.parser")
    for header in soup.find_all("ix:header"):  # hidden inline-XBRL tagging data, not filing text
        header.decompose()
    if SUBJECT == "metals":
        flatten_customer_tables(soup)
    blocks = [el for el in soup.find_all(["p", "div"]) if not el.find(["p", "div"])]
    if SUBJECT == "metals":
        paragraphs = merge_wrapped_lines(blocks)
    else:
        paragraphs = [" ".join(el.get_text(" ").split()) for el in blocks]
    return [p for p in paragraphs if len(p) > 80 and KEYWORDS.search(p)]


if __name__ == "__main__":
    cik = int(sys.argv[1])
    url, form = latest_annual(cik)
    docs = [url] + (list(exhibits(url)) if form == "40-F" else [])
    paragraphs = [p for doc in docs for p in relevant_paragraphs(doc)]
    out = Path(f"data/{SUBJECT}/filings") / f"{cik}.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"SOURCE: {url}\n\n" + "\n\n".join(paragraphs))
    # Keep the form beside the filings, so the public feed can be built from repo files alone.
    forms = Path(f"data/{SUBJECT}/forms.json")
    known = json.loads(forms.read_text()) if forms.exists() else {}
    forms.write_text(json.dumps({**known, str(cik): form}, indent=2, sort_keys=True) + "\n")
    print(url)
    print(f"{len(paragraphs)} relevant paragraphs saved to {out}")