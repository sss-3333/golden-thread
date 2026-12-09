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
}[SUBJECT]
ANNUAL = ("10-K",)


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
    # A filing's exhibits 99.1 and 99.2 (e.g. an 8-K's press release)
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


def relevant_paragraphs(url):
    html = requests.get(url, headers=HEADERS).text
    soup = BeautifulSoup(html, "html.parser")
    for header in soup.find_all("ix:header"):  # hidden inline-XBRL tagging data, not filing text
        header.decompose()
    blocks = [el for el in soup.find_all(["p", "div"]) if not el.find(["p", "div"])]
    paragraphs = [" ".join(el.get_text(" ").split()) for el in blocks]
    return [p for p in paragraphs if len(p) > 80 and KEYWORDS.search(p)]


if __name__ == "__main__":
    cik = int(sys.argv[1])
    url, form = latest_annual(cik)
    paragraphs = relevant_paragraphs(url)
    out = Path(f"data/{SUBJECT}/filings") / f"{cik}.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"SOURCE: {url}\n\n" + "\n\n".join(paragraphs))
    # Keep the form beside the filings, so the public feed can be built from repo files alone.
    forms = Path(f"data/{SUBJECT}/forms.json")
    known = json.loads(forms.read_text()) if forms.exists() else {}
    forms.write_text(json.dumps({**known, str(cik): form}, indent=2, sort_keys=True) + "\n")
    print(url)
    print(f"{len(paragraphs)} relevant paragraphs saved to {out}")