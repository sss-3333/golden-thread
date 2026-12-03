# Golden dataset (metals): rules and process

## What this is

The metals golden dataset is a small set of mining and precious metals filings where a person, not the AI, has recorded the correct supplier and customer relationships. The quality gate compares the AI reader's output against these answers on every prompt or model change, and blocks any change that makes it less accurate or less consistent.

This file defines exactly what counts as a correct answer for metals filings, and how the answers were produced. The semiconductor rules are in [golden/semis/RULES.md](../semis/RULES.md); the process is the same, but what counts as a customer or supplier is different.

## Why it exists

An automated check needs something trustworthy to compare against. An AI can't reliably grade its own work: using one AI to check another just moves the problem, because the checker can be wrong in the same ways. So the definition of "correct" comes from a human.

I'm not a mining specialist, so these answers don't rely on my judgement. They rely on the written rules below, applied the same way to every filing, with each answer reviewed by me. Where a case was unclear, I updated the rules rather than guessing.

## How the answers were produced

I'm not a mining specialist, so I didn't label these by hand. Claude drafted every answer from the rules below, one filing at a time, and I confirmed or corrected each row before it was saved. For each filing in the golden dataset:

1. **Fetch:** `SUBJECT=metals app/fetch.py` saved the relevant paragraphs from the company's latest annual report to `data/metals/filings/<id>.txt`. US miners file a 10-K, other foreign miners a 20-F, and Canadian miners a 40-F, whose annual information form and MD&A are in exhibits 99.1 and 99.2. Customer tables, which have no sentences, are saved as one paragraph each: the introducing sentence followed by the rows as plain text. This step uses a keyword search, not AI reading.
2. **Draft before the AI reader runs:** Claude read the saved file and drafted every relationship that meets the rules below, with the sentence supporting it, as a numbered table plus a list of borderline exclusions. The extraction AI (Azure OpenAI) was never run on these filings first, so its output couldn't influence the answers.
3. **Check for filter misses:** the full filing was searched for "refin", "smelt", "stream", "PMPA", "offtake", "concentrate", "sold to" and the names of companies found, to see whether the keyword filter had dropped anything. Misses are noted as filter problems, not AI problems, and fixed by updating the keywords. Every quote was checked against the saved file with the same matching `verify.py` uses.
4. **Human review:** I approved, rejected or corrected each row. Anything that didn't clearly fit a rule was decided by refining the rules, and noted in the change log at the bottom of this file.

## The rules

**Relationships are recorded from the filing company's point of view:** "who are this company's customers and suppliers?"

**A relationship follows the metal.** A mining supply chain is the path metal takes from the mine to the market, so a relationship counts only if metal, doré or concentrate passes between the two companies.

### Counts as a customer

A named company that the filing company's metal, doré or concentrate goes to. For example:
- A refiner, smelter or toll processor that refines or processes it, even if the filing company pays it a fee and keeps ownership of the metal
- A company that buys it
- A company that receives it under a stream or offtake agreement

### Counts as a supplier

A named company that delivers metal, doré or concentrate to the filing company. For example:
- A mine delivering under a stream the filing company holds
- A company selling it concentrate to process

### Doesn't count

- **Competitors,** even if named alongside customers
- **Partners** where the filing describes no metal changing hands, such as exploration alliances
- **Companies mentioned only in passing,** for example as industry examples or previous owners of a mine
- **Unnamed counterparties,** such as "a major refiner" or "certain customers"
- **Possible future relationships,** such as "may deliver" or "in discussions with"
- **The company's own subsidiaries,** meaning companies it controls (more than 50%)
- **Joint-venture partners in the same mine,** unless one sells metal to the other
- **Government bodies and regulators,** including those collecting mining royalties or taxes, and central banks that buy metal (for example the Bank of Ghana buying Gold Fields' gold), because they buy as a central bank, not as a commercial refiner or buyer
- **Royalty holders,** since they receive a share of revenue, not metal
- **Suppliers of equipment, energy, reagents, contract mining or other services,** since no metal passes to or from them

### Edge cases

- **Partly owned companies:** a company the filing company partly owns but doesn't control (less than 50%) counts as a normal counterparty, not a subsidiary. For example, Sibanye-Stillwater owns about 44% of Rand Refinery, so Rand Refinery is recorded as its customer.
- **Refiners:** always recorded as customers, whether the filing describes them as refining for a fee, buying the gold, or both. A refiner is never recorded as a supplier just because it provides a refining service.
- **Subsidiaries of the counterparty:** when a filing names a wholly-owned subsidiary of the other company, record the parent's trading name in the answer key, for example Wheaton Precious Metals, not Wheaton International. `app/score.py` has an alias so either name scores the same.
- **The relationship type decides:** the same company can be excluded in one filing and a counterparty in another. Franco-Nevada is excluded from Newmont's answers because it holds a royalty there and receives a share of revenue, not metal. In Sibanye-Stillwater's filing it holds a stream and receives gold and platinum, so it is a customer.
- **Joint ventures selling or refining their own output:** when a joint venture sells or refines its own metal or concentrate, the JV's buyer or refiner is not a counterparty of the partner company. For example, Mimosa (a 50:50 joint venture) sends its concentrate to Impala Platinum to be smelted and refined and has begun toll processing at Zimplats, so neither is recorded as Sibanye-Stillwater's customer.
- **Streams:** the same agreement appears in both companies' filings. In the miner's filing, the streaming company is a customer; in the streaming company's filing, the miner is a supplier.
- **Operating subsidiaries:** when a filing names the subsidiary that runs a mine (such as "Newmont Peñasquito"), record the parent company's name, so one company isn't split into several.
- **Past relationships:** count only if the filing describes them as current during the year covered.
- **Streams with no delivery in the covered year:** excluded, for example development-stage projects or deliveries that start after year end. This is a known gap: the delivery table that shows which streams delivered metal is not in the saved file, so the AI reader cannot see it and may list these streams, which would then score as invented.
- **A company that changes owner during the year:** both owners count if each held the mine while metal was delivered, for example Lundin and Boliden at Neves-Corvo and Zinkgruvan in 2025.
- **The same company named more than once:** record it once per relationship type, using the clearest supporting sentence.
- **A company that is both a customer and a supplier:** record both relationships separately.

## Examples

Each sentence below is copied exactly from `data/metals/filings/`.

**Rand Refinery refining Sibanye-Stillwater's gold: customer** (`1786909.txt`)

> Sibanye-Stillwater has appointed Rand Refinery Proprietary Limited (Rand Refinery) to refine all of Sibanye-Stillwater’s South African- produced gold.

Sibanye-Stillwater's gold goes to Rand Refinery to be refined, so Rand Refinery is a customer. Sibanye-Stillwater owns about 44% of it, which is less than control, so it is not a subsidiary.

**Wheaton buying Newmont's Peñasquito silver: customer** (`1164727.txt`)

> The Company is obligated to sell 25 % of silver production from the Peñasquito mine to Wheaton Precious Metals Corporation at the lesser of market price or a fixed contract price, subject to an annual inflation adjustment of up to 1.65 %.

Newmont's silver goes to Wheaton under a stream, so Wheaton is Newmont's customer.

**Sibanye-Stillwater, seen from Wheaton's filing: supplier** (`1323404.txt`)

> On July 16, 2018, Wheaton International entered into a PMPA (the “Stillwater PMPA”) to acquire from Sibanye Gold Limited (“Sibanye-Stillwater”) from the Stillwater and East Boulder mines located in Montana, United States (collectively referred to as the “Stillwater mines”) an amount of gold equal to 100% of the gold production and an amount of palladium equal to: (i) 4.5% of Stillwater mines palladium production until 375 Koz delivered to Wheaton; (ii) thereafter, 2.25% of Stillwater mines palladium production until 550 Koz delivered to Wheaton; and, (iii) 1% of Stillwater mines palladium production thereafter for the life of mine.

Sibanye-Stillwater's Stillwater mines deliver gold and palladium to Wheaton under a stream, so Sibanye-Stillwater is Wheaton's supplier. The filing calls the counterparty "Sibanye Gold Limited" and then names it "Sibanye-Stillwater"; record it as Sibanye-Stillwater. This is the same stream from the other side: in Sibanye-Stillwater's own filing, Wheaton is a customer.

## Answer format

Answers are stored in `golden/metals/<id>.json`, one file per filing, using the same format the AI reader returns:

    [
      {
        "company": "Newmont",
        "counterparty": "Wheaton Precious Metals",
        "relationship": "customer",
        "quote": "The exact sentence from the filing that supports this relationship."
      }
    ]

- `company`: the filing company
- `counterparty`: the other company, using its shortest common name without "Inc", "Corporation" or "Limited"
- `relationship`: `customer` or `supplier`, describing what the counterparty is to the filing company
- `quote`: the supporting sentence, copied exactly from `data/metals/filings/<id>.txt`. When no sentence names the customer and only a customer table does (for example "Customers with revenue in excess of 10% of total Sales"), the quote is the whole paragraph that `app/fetch.py` saves for that table: the sentence that introduces it, followed by its rows as plain text. Copy that paragraph exactly.

## How it's used

- **Accuracy:** the AI's relationships are compared with these answers, to count how many it got right, how many it invented, and how many it missed.
- **Consistency:** the AI reader runs on each golden filing 3 times, to measure how often it returns the same relationships.
- **The quality gate:** if either score drops after a prompt or model change, CI blocks the change and the live version keeps running.
- **The graph:** `app/load.py` publishes the AI's verified output only when the subject's baseline precision is at least 90% (`publish_precision` in `app/config.json`); below that, the graph shows these answer keys. Metals is below it today, so the metals view shows the answer keys.

The human effort is small and only happens once: these answers are saved and reused to test every future change automatically.

## In production

For this project I built the golden dataset myself. In production, it should be built by domain experts, such as mining analysts or people who work in metals trading, using written rules like these. At least two people should label the same filings separately, so their agreement can be measured and the rules tightened where they disagree.

## Maintaining it

- **When the AI fails on a new kind of filing,** that filing is labelled using these rules and added to the dataset, so the test keeps up with real use.
- **When a rule changes,** existing answers are re-checked against it, and the change is recorded below.

## To do

- **Central bank announcements:** central banks that buy metal, such as the Bank of Ghana, are excluded for now. Decide how to treat central bank announcements, for example Ghana's proposed mandatory sale of 20% of large miners' production to the government, and whether any central bank purchase should count.

- **verify.py and malformed rows:** a row with a missing field (for example no `counterparty`) currently makes `verify.py` crash. It should count that row as a failed row and carry on. Seen once in a metals extract run, where the model left `counterparty` out of every Newmont row.

- **Repeat runs in the gate:** the gate should run each prompt version 2 to 3 times and compare average scores. Single runs at temperature 0 varied enough to hide whether a rule helped (see `results/metals/experiments.md`).

- **Summaries on AKS:** the AKS alerts CronJob needs an Azure identity before `SUMMARISE=1` can be turned on there (part of the Terraform identity item).

## Change log

- Initial rules written before labelling the first filing.
- Refiners, smelters and toll processors are recorded as customers, not suppliers, because the metal goes to them.
- Royalty holders and suppliers of equipment, energy, reagents, contract mining or services are excluded, because no metal passes to or from them.
- Companies owned less than 50% count as normal counterparties, not subsidiaries.
- A quote may be a customer table saved by `fetch.py` as one paragraph (the introducing sentence followed by its rows) when no sentence names the customer. Added when Newmont's largest customers, Standard Chartered and JPMorgan Chase, turned out to be named only in a table.
- Central banks that buy metal (the Bank of Ghana) are excluded as government bodies; central bank announcements are on the to-do list.
- `fetch.py` now joins the printed-line fragments of 20-F text into whole paragraphs and keeps "refined by" and "refining agreement" text. Found while labelling Gold Fields, where the Perth Mint's refining of all Australian gold had been dropped.
- When a filing names a wholly-owned subsidiary of the counterparty, the answer key uses the parent's trading name (Wheaton Precious Metals, not Wheaton International), and `score.py` aliases the subsidiary name.
- Recorded that the relationship type decides: Franco-Nevada is excluded as a royalty holder at Newmont but is a customer, as a stream counterparty, at Sibanye-Stillwater.
- Streams with no metal delivered in the covered year are excluded. Known gap: the delivery table is not in the saved file, so the AI cannot see it. Decided while labelling Wheaton.
- Sabina is recorded as B2Gold (its parent), with a `score.py` alias; metals prompt now includes the parent-trading-name rule for wholly-owned subsidiaries.
- Rewrote "How the answers were produced" to say Claude drafted the answers from these rules and I confirmed or corrected each one.
- Hemlo Mining added to Wheaton's answers as a supplier: the MD&A credits the Hemlo PMPA for 2025 production, so metal passed in 2025.
- A joint venture's own buyer or refiner is not a counterparty of the partner company (Impala Platinum and Zimplats at Mimosa, in Sibanye-Stillwater's filing). `score.py` gained aliases for MKS, Hudbay and First Majestic.
