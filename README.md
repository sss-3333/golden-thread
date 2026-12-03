# Golden Thread

I use AI to read company filings from the SEC and pull out who supplies whom, plus the news companies file. Every answer has to quote the filing it came from. Every change is scored against an answer key before it goes live.

## The question

**How do you make AI-generated knowledge verifiable, measurable and maintainable as the underlying models and prompts change?**

AI can be confidently wrong, and a missed detail in financial documents can put investors at risk. So every prompt, model or code change is checked by an automated [quality gate](.github/workflows/quality-gate.yml) that answers one question: *is this AI at least as accurate as the last approved version?* Every run is recorded in [GitHub Actions](https://github.com/sss-3333/golden-thread/actions/workflows/quality-gate.yml).

## Two subjects

The same pipeline runs for two subjects. The `SUBJECT` setting picks the filings, prompt, company list and answer key.

| | Semiconductors | Precious metals |
|---|---|---|
| **Companies** | NVIDIA, Qualcomm, Qorvo, Skyworks, Cirrus Logic ([list](data/semis/companies.json)) | Newmont, Hecla Mining, Gold Fields, Sibanye-Stillwater, Wheaton Precious Metals ([list](data/metals/companies.json)) |
| **Filings read** | 10-K annual reports | Annual reports (10-K, 20-F and 40-F, since most of these miners aren't US companies), plus 8-K and 6-K news filings |
| **Prompt** | [semis.txt](app/prompts/semis.txt) | [metals.txt](app/prompts/metals.txt) |
| **What the site shows** | A [search page](https://golden-thread.labs.trackance.co.uk): a company's suppliers and customers, each with its quote and a link to the filing, and recent 8-K events that could affect it | A [news page](https://golden-thread.labs.trackance.co.uk/metals): checked summaries of 8-K and 6-K news, a link to the exact line in the filing, a filter by metal, and each company's supply chain links |

## How it works

```mermaid
flowchart LR
    A[SEC EDGAR<br/>filings] -->|fetch.py| B[Customer and supplier<br/>paragraphs]
    B -->|extract.py<br/>Azure OpenAI| C[Relationships<br/>with quotes]
    C -->|verify.py| D{Quote in<br/>the filing?}
    D -->|no| X[Rejected]
    D -->|yes| E[score.py<br/>against the answer key]
    E -->|gate.py| G{Gate}
    G --> N[(Neo4j graph<br/>and site)]
    G --> F[Public<br/>JSON feed]
```

- [fetch.py](app/fetch.py) downloads each company's latest annual report from SEC EDGAR and keeps the paragraphs that mention customers or suppliers.
- [extract.py](app/extract.py) asks Azure OpenAI (`gpt-4.1-mini`, temperature 0) for relationships, each with a quote.
- [verify.py](app/verify.py) rejects any answer whose quote isn't in the filing, or that is missing a field.
- [score.py](app/score.py) compares the rest with the answer key, and [gate.py](app/gate.py) decides whether the change can merge.
- [load.py](app/load.py) loads the graph. A [weekly CronJob](gitops/pipeline.yaml) on AKS reruns the pipeline, and a [refill Job](gitops/refill.yaml) reloads the graph from Git after every deploy.
- [alerts.py](app/alerts.py) runs [every hour](gitops/alerts.yaml). It finds new 8-K and 6-K filings and asks the AI for a one-line summary and the sentence it's based on. A summary is shown only if that sentence is in the filing or its press-release exhibits.

### Knowledge graph

<p align="center">
  <img src="results/graph-1.png" alt="Knowledge graph: chipmakers and their suppliers" width="49%">
  <img src="results/graph-2.png" alt="Knowledge graph: Skyworks and its customers" width="49%">
</p>

The site's source of truth is a map of which companies supply which. Every link has been checked against the exact sentence and filing it came from.

![Search page](results/search.png)

## How it's checked

### The gate

```mermaid
flowchart TD
    R[Extraction runs 3 times<br/>on the answer-key filings] --> M[Median precision<br/>and median recall]
    M --> Q{Each within 5 points<br/>of the baseline?}
    Q -->|no| F[Fail: the PR can't merge]
    Q -->|yes| P[Pass]
    P --> T{Baseline precision<br/>at least 90%?}
    T -->|yes| AI[AI output published]
    T -->|no| K[Answer keys shown instead]
```

The gate runs on every pull request. It only runs extraction when a PR changes a prompt, the extract, verify, score or gate code, an answer key or a baseline. It also runs every Monday. The [90% publish rule](app/config.json) decides what the graph and the feed show.

| Subject | Precision | Recall | Result |
|---|:---:|:---:|---|
| Semiconductors | **100%** | **97%** (64 of 66) | Published: the site shows the AI's output |
| Precious metals | **46%** | **67%** | Blocked: the site shows the 26 links in the answer key |

The metals numbers are the median of six runs ([baseline](results/metals/baseline.json)). With precision under 90%, more than half of the AI's metals answers were wrong, so it doesn't publish them. The metals page shows the 26 relationships I confirmed instead. For news, 25 metals filings were found and 19 passed the quote check. Of the other six, two failed the check and four were too short to summarise. The site shows only the 19.

### Why the gate uses the median of 3 runs

At first the gate ran extraction once and failed on any drop below the baseline. Then, on [PR #43](https://github.com/sss-3333/golden-thread/pull/43), the semis prompt hadn't changed, but one run scored 82% recall instead of 97%. The model had left the counterparty out of all 10 of Qualcomm's rows, so `verify.py` rejected them. One bad run would have blocked an unrelated change. So the gate now runs extraction 3 times per subject and compares the median with the baseline, with a 5-point margin. On that PR, the runs were 82%, 97% and 97%, and the median was 97%.

The metals baseline was reset the same way. The first one came from a single run that scored at the top of its range. It's now the median of six runs. The prompt experiments and the reset are in [results/metals/experiments.md](results/metals/experiments.md).

### Semiconductor findings

- **[Key findings](results/EXPERIMENTS.md#key-findings):** the AI was confidently wrong, so it couldn't be relied on to flag its own mistakes
- **[Prompt comparison](results/EXPERIMENTS.md#prompt-comparison):** a deliberately vague prompt dropped recall to 30%, and the gate [blocked the PR](https://github.com/sss-3333/golden-thread/pull/2/checks)
- **[Model comparison](results/EXPERIMENTS.md#model-comparison):** a bigger model gained one relationship at about 5 times the cost, and the cheapest was unreliable

![Gate blocked the PR](results/gate-blocked-pr.png)

## The answer keys

The AI can't reliably grade its own work, so each subject has an answer key of 5 filings that a person has checked.

- **Semiconductors:** I labelled 5 filings by hand (66 relationships), before looking at the AI's output, following [golden/semis/RULES.md](golden/semis/RULES.md) and using a small [review tool](app/review.py). [Example](golden/semis/1045810.json).
- **Precious metals:** I'm not a mining specialist. Claude drafted every answer from [golden/metals/RULES.md](golden/metals/RULES.md), one filing at a time, before the extraction AI had seen those filings. I confirmed or corrected each row (26 in all). The rules file also records every decision and change. [Example](golden/metals/1323404.json).

In production, domain experts would label more filings.

## The feed

Other sites can use the data without touching the database. After each merge to main, [export.py](app/export.py) builds a JSON file per subject from the repo, and the [build workflow](.github/workflows/build.yml) uploads it to Azure Blob Storage. Only main can write to it: the upload uses its own identity, which trusts only the main branch ([feed.tf](infra/feed.tf)). Anyone can read it.

```mermaid
flowchart LR
    R[Repo files<br/>verified output, answer keys,<br/>events.json] -->|export.py<br/>on merge to main| B[(Blob Storage<br/>written only from main)]
    R -->|refill Job<br/>after each deploy| N[(Neo4j)]
    N --> S[My site]
    B --> D[Demo consumer<br/>cached for an hour]
    D -.->|feed unreachable| C[Last good copy]
```

- **URL:** `https://goldenthreadfeed.blob.core.windows.net/feed/v1/{subject}/latest.json`, where the subject is `semis` or `metals`. Each upload also keeps a dated copy, `{YYYY-MM-DD}.json`.
- **Format (v1):** `schema_version`, `generated_at`, `subject`, and two lists:
  - `relationships`: `from`, `to`, `reported_by`, `quote`, `link`, `form`, and `evidence`. `evidence` is `ai, gated` for published AI output or `answer key`. Metals relationships also have `metals`.
  - `events`: `company`, `date`, `form`, `type`, `summary`, `quote` and `link`. Only summaries that passed the quote check are included. Today only metals has events, because only its summaries are saved in the repo ([events.json](data/metals/events.json)).
- **Versioning:** a breaking change would go to `v2/`, so existing readers keep working.

The [demo consumer](demo-consumer/) is a small Next.js site that reads the metals feed. It fetches the feed on the server at most once an hour and saves each good copy. If the feed can't be reached, it shows the last good copy.

![Demo consumer](docs/demo-consumer.png)

## Sources and next steps

I used SEC EDGAR because it's free and consistent. It covers every company that files with the SEC, including foreign miners through 20-F, 40-F and 6-K filings.

The steps after fetching don't depend on the source. Any document that names companies can go through the same extract, quote-check, score and gate steps. Possible sources:
- refiners' responsible-sourcing compliance reports;
- central bank announcements, the next item on the metals page;
- Form SD conflict-minerals filings;
- paid supply-chain data.

A new commodity needs three things: a prompt, a company list and an answer key with its rules. The pipeline, gate, graph and feed stay the same.

## Platform
AI Output Measured ✅ ➡️ Ensure it could run on secure, consistent and repeatable infra. 

Golden Thread runs on my existing [AKS platform](https://github.com/sss-3333/trackance-aks) as a second app, rather than its own cluster. The cluster is built with [Terraform](https://github.com/sss-3333/trackance-aks/blob/main/infra/modules/aks/main.tf) and deployed with GitOps through ArgoCD's [app of apps](https://github.com/sss-3333/trackance-aks/blob/main/gitops/root.yaml) pattern.

Golden Thread brings only its own pieces: a namespace, [its Kubernetes files](gitops/), an Azure identity and [one ArgoCD entry](https://github.com/sss-3333/trackance-aks/blob/main/gitops/apps/golden-thread.yaml).

Everything shared is already on the platform, so Golden Thread gets it with no setup:

- **HTTPS:** [cert-manager](https://github.com/sss-3333/trackance-aks/blob/main/gitops/apps/cert-manager.yaml) with a [Let's Encrypt issuer](https://github.com/sss-3333/trackance-aks/blob/main/gitops/issuers/letsencrypt.yaml)
- **DNS:** [ExternalDNS](https://github.com/sss-3333/trackance-aks/blob/main/gitops/apps/external-dns.yaml)
- **Traffic:** [ingress-nginx](https://github.com/sss-3333/trackance-aks/blob/main/gitops/apps/ingress-nginx.yaml)
- **Monitoring:** [Prometheus and Grafana](https://github.com/sss-3333/trackance-aks/blob/main/gitops/apps/monitoring.yaml), for health and resource use. See the [dashboards](results/EXPERIMENTS.md#dashboards)

### Tradeoff
- sharing cluster resources and dependencies = shared failure could affect both!
- To avoid, in production, I'd introduce stronger isolation through resource quotas, network policies and separate Argo CD projects.

## Deployments

From [gitops/api.yaml](gitops/api.yaml):

- API runs with two replicas and rolling updates, so new pods only receive traffic once their **readiness** checks pass.
- **Liveness** checks restart stuck containers, and because ArgoCD manages the desired state from Git, rollback is a Git Revert
- Both replicas run on the platform's one node, so they keep the API up through a pod crash, but not a node failure

### Subdomain

The site lives at [golden-thread.labs.trackance.co.uk](https://golden-thread.labs.trackance.co.uk) (live while the platform is running). ExternalDNS creates the address and cert-manager the certificate, both from [one ingress](gitops/api.yaml).

![Live site](results/site.png)

## CI/CD, Security and operations

- **Every change through a pull request:** main is what gets built and deployed, so it's protected. Nothing merges without passing the quality gate and the image scan, as this [blocked PR](https://github.com/sss-3333/golden-thread/pull/2) shows
- **Scanned images:** every build is [scanned with Trivy](.github/workflows/build.yml) before it can be published
- Once merged, the image is published to Azure Container Registry, and Argo CD handles deployment to AKS
- **No API keys:** GitHub Actions authenticates to Azure using OIDC, and the pipeline running inside Kubernetes uses Azure Workload Identity, so neither needs stored Azure credentials. [workload identity](infra/pipeline.tf)
- Cluster access is managed through Entra ID
- **Private database:** users only reach Neo4j through the API's fixed, parameterised queries
- For monitoring, the platform already collects resource usage, pod restarts and job status through Prometheus and Grafana. Alertmanager notifications aren't configured yet, so that's one operational improvement I'd make.
- Once a change is deployed, a weekly Kubernetes CronJob processes filings and updates the knowledge graph.
- **HTTPS everywhere public:** the site uses a free Let's Encrypt certificate, issued and renewed automatically by the platform's cert-manager

![Certificate](results/cert.png)

## Bringing it live

To keep costs down, I destroy the platform between sessions. The platform's [Terraform Apply](https://github.com/sss-3333/trackance-aks/actions) recreates the infrastructure, Argo CD restores the applications from Git, and Golden Thread then fills its own graph: a [refill Job](gitops/refill.yaml) loads both subjects and their events after each sync, with no model calls, and the secrets come from [Key Vault](infra/keyvault.tf) through the CSI driver.

What's still manual:
- **Point the identities at the new cluster:** run [infra/sync-issuer.sh](infra/sync-issuer.sh). The cluster's OIDC issuer changes on every rebuild; the script writes it to `infra/terraform.tfvars` and updates only the federated credentials.
- **Restore the Web investigator links:** replay the saved research with Parallel's API (step 3 below), which needs an API key and costs a little.
- **Bump the API image:** `gitops/api.yaml` pins an image by commit, so a new API version needs a one-line PR. The Jobs and CronJobs run the latest `main` image.

Possible hardening: turn off shared keys on the feed storage account (`shared_access_key_enabled = false`, with `storage_use_azuread = true` in the provider), since uploads already use Entra ID.

## Cost

| | Nodes | Cost a day |
|---|---|---|
| **Before** (30 November) | 2 x Standard_B2s_v2 | £5.11 |
| **After** | 1 x Standard_B2s_v2 | [AFTER figure to be filled in] |

- **Requests from real usage:** I set CPU and memory requests and limits from 4.7 days of Prometheus data, so the scheduler knows what each pod actually needs
- **Then scaled 2 → 1:** with accurate requests everything fits on one node, which removes a VM and its disk. That's what lowers the bill, not the requests themselves
- **Trade-off:** the single node is a single point of failure. If it fails, the whole platform is down until AKS replaces it, including Golden Thread, Trackance and the monitoring

## Design choices

### Infrastructure

| Choice | Why | Trade-off |
|---|---|---|
| **Reusing an existing AKS platform** | Golden Thread brings only its own pieces: a namespace, its Kubernetes files, an identity and one ArgoCD entry. DNS and HTTPS come from the platform automatically, under its subdomain. In most organisations a shared platform runs many apps like this | I destroy the platform between sessions to save cost, so one apply brings every app back up, including Trackance. A shared cluster in production would also need per-team guardrails: resource quotas, network policies and a separate ArgoCD project |
| **A single node** | Once requests matched real usage, one Standard_B2s_v2 runs everything: in December it ran at about 14% CPU, with requests taking about 80% of its memory. Dropping the second node removes a VM and its disk, the two biggest items on the bill | A single point of failure: if the node fails, every app, ArgoCD and the monitoring are down until AKS replaces it. Memory is also tight, so a new app would need a second node. In production I'd run at least 2 nodes across availability zones |
| **Quality gate on every PR** | Any change to extraction runs 3 times per subject, and it can't merge if the median precision or recall falls more than 5 points below the baseline. The baseline only moves through a reviewed PR | Each such PR costs a few pence in AI calls. The margin absorbs run-to-run variation, but it also lets a small real drop through |
| **Monitoring from the platform** | Golden Thread gets Prometheus and Grafana from the platform with no setup: pod CPU, memory, restarts and job status are collected automatically | Alertmanager is off on the platform, so alerts show in Grafana but aren't sent anywhere yet |
| **Shared platform layers, reused by every app** | The platform is built once, in layers: Terraform for the cluster, registry and identities, and ArgoCD for the shared add-ons (cert-manager for HTTPS, ExternalDNS for DNS, ingress, Prometheus and Grafana), each from a pinned Helm chart. Any app on the cluster gets HTTPS, DNS, monitoring and a registry by adding its own files, without changing the platform. Golden Thread needed one ingress file for a public HTTPS address | All apps share the same versions of these add-ons, so upgrading one (for example cert-manager) affects every app and has to be tested across all of them |
| **Safe rolling updates** | A new API version only receives traffic once its readiness check passes, and the old pods stay up until then | No canary stage: a bad version that passes its health check still reaches all users |
| **Self-healing** | Liveness checks restart a stuck API, 2 replicas keep it up during restarts, and ArgoCD undoes any manual change to the cluster | Changes must go through Git, even in an emergency. Both replicas share one node, so they cover pod crashes, not a node failure |
| **Cluster access through Entra ID only** | Local Kubernetes accounts are disabled, so every engineer signs in with their Azure identity and permissions | Needs Azure access set up for each engineer |
| **Every change through a pull request** | Main is what gets built and deployed, so it's protected: nothing merges without passing the quality gate and the image scan. Main is always releasable, and every change has a record of its checks | Slower for small changes like docs, and each PR costs a few pence in AI calls. As a solo project there's no second reviewer; in a team I'd also require an approval |
| **Scan on every PR, publish only from main** | Vulnerabilities block the merge, and only reviewed code becomes an image | The base image is patched at build time, so builds can differ slightly day to day. Distroless would reduce this but doesn't ship Python 3.12 |
| **Weekly CronJobs** | Keeps it simple and rebuilds the graph regularly | Since annual reports come once a year, in production I'd trigger it on new filings instead, the way the hourly alerts job already watches for 8-Ks and 6-Ks |
| **Feed written only from main** | Only reviewed code can change what other sites read. The upload identity trusts only the main branch, and readers need no key | Anyone can read it, which is fine for public filings. Readers need their own cache, as the demo consumer has |
| **Neo4j private, API with fixed queries** | Users only reach the graph through fixed, parameterised queries, never the database itself | The free Neo4j edition has no read-only users, so the protection is in the API |

### Application

| Choice | Why | Trade-off |
|---|---|---|
| **Answer keys checked by a person** | The AI can't reliably grade itself. I labelled the semis filings by hand. Claude drafted the metals ones from written rules, and I confirmed each row. Both were done before the extraction AI saw those filings, so its answers couldn't influence them | 5 filings per subject give a rough score, not a guarantee. In production this needs domain experts and two labellers per filing |
| **Publish only above 90% precision** | Below that, many of the AI's answers are wrong, so the site shows the answer keys instead (metals today) | The metals graph only covers the 5 answer-key filings until the AI improves |
| **The graph is rebuildable** | Neo4j's contents come from files in Git, so the refill Job recreates the graph and the metals news after every deploy, with no AI calls | The Web investigator links and the semis summaries aren't in Git. The alerts job writes the semis summaries again (about 25 AI calls), and the Web links need a manual replay |
| **News summaries tied to a sentence** | The AI summarises each 8-K or 6-K and names the sentence it used. The summary is only shown if that sentence is in the filing or its press-release exhibits. Results are saved, so no filing is paid for twice | This proves the sentence exists, not that the summary describes it fairly |
| **Shared name rules** | Scoring and the graph use the same rules to match company names, so "TSMC" and "Taiwan Semiconductor" are one company in both | The alias list is maintained by hand |
| **Every relationship must quote its source** | A quote that isn't in the filing is rejected, so nothing reaches the graph without evidence | Catches invented relationships, not wrong ones with a real quote. That's what the golden dataset is for |

## Azure resources (Terraform)

All Azure resources are defined in Terraform in [infra/](infra/), as a few plain files rather than modules, since each is only built once:

- **Azure OpenAI** account and a `gpt-4.1-mini` deployment, pinned to version `2025-04-14` with auto-upgrade off, so the model only changes through a reviewed PR ([main.tf](infra/main.tf))
- **GitHub login** identity with OIDC, limited to this repo's main branch and pull requests, with access to the AI account and the container registry ([github.tf](infra/github.tf))
- **Pipeline** identity for the CronJobs on AKS, with access to the AI account only ([pipeline.tf](infra/pipeline.tf))
- **Feed** storage account, with public read and its own upload identity, trusted only from main ([feed.tf](infra/feed.tf))
- **Key Vault** for the Neo4j password and the SEC user agent, read on the cluster by a read-only identity ([keyvault.tf](infra/keyvault.tf))

## Limitations

- Filings only name major customers and suppliers, and some hide them as "Customer A"
- Customers are disclosed more reliably than suppliers
- 5 answer-key filings per subject give a rough score, not a guarantee
- The metals AI isn't good enough to publish yet (46% precision), so the metals graph only covers the answer keys
- Only companies that file with the SEC are covered
- The platform runs on a single node, so a node failure takes the site offline until AKS replaces it

## Run it locally

Prerequisites: Docker, an Azure login with access to the AI account (`az login`), and the `NEO4J_*` settings.

```bash
docker run -d --name neo4j -p 127.0.0.1:7474:7474 -p 127.0.0.1:7687:7687 -e NEO4J_AUTH=neo4j/$NEO4J_PASSWORD neo4j:5.26
pip install -r requirements.txt
python app/extract.py && python app/verify.py && python app/score.py
python app/load.py
SUBJECT=metals python app/load.py && SUBJECT=metals python app/alerts.py
uvicorn api:app --app-dir app
```

Then open http://localhost:8000 and http://localhost:8000/metals. `SUBJECT` defaults to `semis`.

## Bringing the platform back up

Bring up the platform: [trackance-aks](https://github.com/sss-3333/trackance-aks) → Actions → **Terraform Apply**

1. Point the identities at the new cluster:
```bash
az aks get-credentials -g rg-trackance-aks -n aks-trackance-aks --overwrite-existing
./infra/sync-issuer.sh
```

2. Argo CD deploys everything else. Neo4j and the API read their secrets from Key Vault, and the refill Job fills the graph and the events. To check:
```bash
kubectl -n golden-thread wait --for=condition=complete job/refill --timeout=15m
```

The site is then live at https://golden-thread.labs.trackance.co.uk.

The secrets only need setting once, since Key Vault outlives the cluster: `./infra/seed-secrets.sh` copies them from the cluster's `neo4j-auth` and `sec` secrets.

### 3. Restore the Web investigator links (Parallel's Web API)

The [Web investigator](#additional-service-web-investigator) links live in Neo4j on AKS, so they're lost when the platform is destroyed. This replays the saved research in `data/semis/agent/` and re-checks every quote with Parallel's Extract API, without new web searches.

In one terminal, connect to Neo4j on AKS:
```bash
kubectl -n golden-thread port-forward svc/neo4j 7688:7687
```

In a second terminal:
```bash
source .venv/bin/activate
export PARALLEL_API_KEY='your_key'
export NEO4J_URI=bolt://localhost:7688
export NEO4J_USER=neo4j
export NEO4J_PASSWORD="$(kubectl -n golden-thread get secret neo4j-auth -o jsonpath='{.data.NEO4J_PASSWORD}' | base64 -d)"
python -u app/agent.py ASML
```

Stop the port-forward once it finishes. Search ASML on the site to check that links labelled **Web** are back.

## Additional service: Web investigator

An agent that extends the graph beyond SEC filings, by researching companies across the web and following the supply chain hop by hop. Built at the Agentic Web build night (Parallel x No Agenda).

[agent.py](app/agent.py) gives a company to Parallel's [Task API](https://docs.parallel.ai/task-api/task-quickstart), which researches it across the web and returns relationships with an exact quote and source URL. Every claim then goes through the same rule as the main pipeline: the page is fetched with Parallel's Extract API, and the claim is rejected unless the quote is on it. Verified links go into Neo4j, and the companies found are researched in the next hop.

- **Many sources per company:** the main pipeline reads one filing per company; the agent reads filings, press releases and news
- **Connects the dots:** no single source links ASML to Apple, but the verified links from different sources join into a path
- **Same name rules:** links use the shared `key()` rules, so the same company from different sites becomes one node
- **Capped:** 3 hops and 10 companies per hop, so a run costs well under $1

| Sources cited | Links verified | Rejected |
|:---:|:---:|:---:|
| 129 | 141 | 11 |

![Web investigator terminal results](results/parallel-agent-terminal.png)
![Web investigator graph](results/parallel-agent-graph.png)

## Status

- [x] Fetch filings from SEC EDGAR
- [x] AI reader with quoted sources
- [x] Quote verification
- [x] Golden dataset
- [x] Quality gate in CI
- [x] Model comparison
- [x] Neo4j graph
- [x] Terraform for the Azure AI setup
- [x] Platform on AKS with GitOps
- [x] Live alerts
- [x] Additional: Web Investigator with Parallel
- [x] Second subject: precious metals, with its own answer key
- [x] News summaries checked against the filing
- [x] Gate on the median of 3 runs, publishing only above 90% precision
- [x] Public JSON feed and a demo consumer
- [x] Automated rebuild: Key Vault secrets and graph refill
- [ ] Central bank announcements
