import json
import re
import sys
import os
from pathlib import Path

from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import AzureOpenAI

CONFIG = json.loads(Path("app/config.json").read_text())
SUBJECT = os.environ.get("SUBJECT", "semis")

FOCUS = {
    "semis": re.compile(
        r"accounted for|% of (our )?(net |total )?(revenue|sales)|sole source|single source"
        r"|limited number of suppliers|foundr|contract manufactur|assembly and test"
        r"|(largest|significant|major|key) customers?|customers include|suppliers include",
        re.I,
    ),
    "metals": re.compile(
        r"accounted for|% of (our )?(net |total )?(revenue|sales)|sole source|single source"
        r"|%[^.;]{0,60}\bof (the Company[’']s |our |its )?(net |total )?(revenues?|sales)"
        r"|off-?take|refiner|refinery|smelter(?!s? returns?)|toll (treat|process|refin)|\bstream(s|ing)? (agreement|interest|arrangement|partner)"
        r"|entered into (a|an|the)\b[^.;]{0,40}?\bPMPA\b|under (the|this|that|its|each)\b[^.;]{0,60}?\bPMPA\b"
        r"|(?-i:[A-Z][\w’'-]*)[”\"]? PMPA\b|precious metals? purchase agreements?"
        r"|refined by|refining agreements?"
        r"|concentrates? (is |are |was |were )?sold|sold (its |our )?(gold|silver|doré|dore|concentrate|metal)s? to"
        r"|(largest|significant|major|key) customers?|customers include|suppliers include|contract min",
        re.I,
    ),
}[SUBJECT]


def focus(text):
    paragraphs = text.split("\n\n")
    return "\n\n".join(p for p in paragraphs[1:] if FOCUS.search(p))


def extract(cik, company):
    text = focus(Path(f"data/{SUBJECT}/filings/{cik}.txt").read_text())
    prompt = Path(f"app/prompts/{SUBJECT}.txt").read_text()
    prompt = prompt.replace("{company}", company).replace("{text}", text)

    token_provider = get_bearer_token_provider(
        DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default"
    )
    client = AzureOpenAI(
        azure_endpoint=CONFIG["endpoint"],
        azure_ad_token_provider=token_provider,
        api_version=CONFIG["api_version"],
        max_retries=5,
    )
    response = client.chat.completions.create(
                model=os.environ.get("DEPLOYMENT", CONFIG["deployment"]),
        temperature=0,
        max_tokens=8000,
        messages=[{"role": "user", "content": prompt}],
    )
    if response.choices[0].finish_reason == "length":
        raise RuntimeError(f"{company}: reply was cut off at max_tokens, so the extraction is incomplete")
    reply = response.choices[0].message.content.strip().removeprefix("```json").removesuffix("```")
    relationships = json.loads(reply)
    for r in relationships:
        r["company"] = company
    return relationships


def save(cik, company):
    relationships = extract(cik, company)
    out = Path(f"data/{SUBJECT}/extracted/{cik}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(relationships, indent=2))
    print(f"{cik} ({company}): {len(relationships)} relationships")


if __name__ == "__main__":
    if len(sys.argv) == 3:
        save(sys.argv[1], sys.argv[2])
    else:
        for cik, company in json.loads(Path(f"data/{SUBJECT}/companies.json").read_text()).items():
            company = company if isinstance(company, str) else company["name"]
            save(cik, company)