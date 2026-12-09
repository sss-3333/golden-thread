# Golden Thread

A supply-chain knowledge graph built from company filings by an AI whose answers are checked, scored and gated.

## The question

**How do you make AI-generated knowledge verifiable, measurable and maintainable as the underlying models and prompts change?**

AI can be confidently wrong, and a missed detail in financial documents can put investors at risk. So every prompt, model or code change is checked by an automated [quality gate](.github/workflows/quality-gate.yml) that answers one question: *is this AI at least as accurate as the last approved version?* Every run is recorded in [GitHub Actions](https://github.com/sss-3333/golden-thread/actions/workflows/quality-gate.yml).

## How it works

Any prompt, model or code change goes through the pull request checks first. The AI reader [extracts](app/extract.py) relationships using [this prompt](app/prompts/semis.txt), and [verify.py](app/verify.py) rejects any quote not found in the filing. [score.py](app/score.py) scores the rest against the golden dataset, and [gate.py](app/gate.py) blocks the change if the median precision or recall of 3 runs falls more than 5 points below the [baseline](results/semis/baseline.json). Once merged, the same pipeline runs [weekly on AKS](gitops/pipeline.yaml) and [loads](app/load.py) the verified relationships into Neo4j.

```mermaid
flowchart LR
    subgraph PR[On every pull request]
        P[Prompt, model<br/>or code change] --> C1[AI reader<br/>on golden filings]
        C1 -->|verify.py| D1{Quote in<br/>filing?}
        D1 -->|no| X1[Rejected]
        D1 -->|yes| F{Score holds?}
        G[Golden dataset<br/>hand-checked] -->|score.py, gate.py| F
        F -->|drops| Y[Change blocked]
        F -->|holds| Z[Merged to main]
    end
    subgraph AKS[Weekly on AKS]
        A[SEC EDGAR<br/>10-K filings] -->|fetch.py| B[Customer and supplier<br/>paragraphs]
        B -->|extract.py<br/>Azure OpenAI| C2[AI reader<br/>relationships + quotes]
        C2 -->|verify.py| D2{Quote in<br/>filing?}
        D2 -->|no| X2[Rejected]
        D2 -->|yes| N[(Neo4j<br/>knowledge graph)]
        N -->|api.py| S[Search page<br/>with sources]
    end
    Z -->|build, scan,<br/>deploy| C2
```

### Knowledge graph

<p align="center">
  <img src="results/graph-1.png" alt="Knowledge graph: chipmakers and their suppliers" width="49%">
  <img src="results/graph-2.png" alt="Knowledge graph: Skyworks and its customers" width="49%">
</p>

The site's source of truth: a map of which companies supply which, built by AI from SEC annual reports, where every link has been checked against the exact sentence and filing it came from.

![Search page](results/search.png)

## Golden dataset

The AI can't reliably grade its own work, so the answer key comes from a person. I labelled 5 filings by hand, before looking at the AI's output, following written [rules](golden/semis/RULES.md) and using a small [review tool](app/review.py). Here's an [example](golden/semis/1045810.json). In production this would be done by domain experts, on more filings.

## Findings

| Precision | Recall | Duplicates |
|:---:|:---:|:---:|
| **100%** | **97%** (64 of 66) | **1** |

- **[Key findings](results/EXPERIMENTS.md#key-findings):** the AI was confidently wrong, so it couldn't be relied on to flag its own mistakes
- **[Prompt comparison](results/EXPERIMENTS.md#prompt-comparison):** a deliberately vague prompt dropped recall to 30%, and the gate [blocked the PR](https://github.com/sss-3333/golden-thread/pull/2/checks)
- **[Model comparison](results/EXPERIMENTS.md#model-comparison):** a bigger model gained one relationship at about 5 times the cost, and the cheapest was unreliable

![Gate blocked the PR](results/gate-blocked-pr.png)

### The gate

The gate runs extraction 3 times and compares the median precision and recall with the baseline, with a 5-point margin. One run can be unlucky: on one pull request the prompt hadn't changed, but one run scored 82% recall instead of 97%. The model had left the counterparty out of all 10 of Qualcomm's rows, so `verify.py` rejected them. The runs were 82%, 97% and 97%, and the median was 97%.

The AI's output is only published if the baseline precision is at least [90%](app/config.json). Below that, the graph and the feed show the hand-labelled answer key instead.

## The feed

Other sites can read the published relationships without touching the database: `https://goldenthreadfeed.blob.core.windows.net/feed/v1/semis/latest.json`, with a dated copy for each upload. After each merge to main, [export.py](app/export.py) builds it from the repo and the [build workflow](.github/workflows/build.yml) uploads it to Azure Blob Storage. Only main can write to it: the upload uses its own identity, which trusts only the main branch ([feed.tf](infra/feed.tf)). Anyone can read it.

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

## Agents: who did what, and what they're allowed to use

The gate checks whether the AI's answers are true. It doesn't say who produced them, or what the programs that run on their own are allowed to touch. After a talk on securing autonomous agents, I added two things.

**Every record says who made it.** Each relationship and event carries a stamp from [provenance.py](app/provenance.py), and the graph and the feed both keep it:

- `produced_by`: the extractor, the Web investigator or the alerts job
- `identity`: what it ran as, for example `id-golden-thread-pipeline` on AKS, or `local` from my laptop
- `model`: the exact model version Azure reports, which shows if the model behind my deployment ever changes
- `prompt_hash`: a fingerprint of the prompt file
- `commit`: the code it ran from

![A relationship stamped with the agent, identity, commit, prompt and model that made it](results/agent-stamp.png)

**Each agent declares what it may use.** [agents.yaml](agents.yaml) lists every workload with the service account it runs as, the secrets it may read and the hosts it should reach. It also lists each Azure identity with the only roles it may hold. [check_agents.py](app/check_agents.py) runs on every pull request and fails if Kubernetes or Terraform gives an agent more than that. Here it passes, then fails after I gave the GitHub identity an Owner role:

![The check passing, then failing on an Owner role](results/agent-check-fail.png)

Writing the manifest also found a real gap: the weekly pipeline needed the SEC user agent to look up filing forms, and didn't have it.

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
| **Quality gate on every PR** | Any change to extraction runs 3 times, and it can't merge if the median precision or recall falls more than 5 points below the baseline. The AI's output is only published if the baseline precision is at least 90%. The baseline only moves through a reviewed PR | Each such PR costs a few pence in AI calls. The margin absorbs run-to-run variation, but it also lets a small real drop through |
| **Monitoring from the platform** | Golden Thread gets Prometheus and Grafana from the platform with no setup: pod CPU, memory, restarts and job status are collected automatically | Alertmanager is off on the platform, so alerts show in Grafana but aren't sent anywhere yet |
| **Shared platform layers, reused by every app** | The platform is built once, in layers: Terraform for the cluster, registry and identities, and ArgoCD for the shared add-ons (cert-manager for HTTPS, ExternalDNS for DNS, ingress, Prometheus and Grafana), each from a pinned Helm chart. Any app on the cluster gets HTTPS, DNS, monitoring and a registry by adding its own files, without changing the platform. Golden Thread needed one ingress file for a public HTTPS address | All apps share the same versions of these add-ons, so upgrading one (for example cert-manager) affects every app and has to be tested across all of them |
| **Safe rolling updates** | A new API version only receives traffic once its readiness check passes, and the old pods stay up until then | No canary stage: a bad version that passes its health check still reaches all users |
| **Self-healing** | Liveness checks restart a stuck API, 2 replicas keep it up during restarts, and ArgoCD undoes any manual change to the cluster | Changes must go through Git, even in an emergency. Both replicas share one node, so they cover pod crashes, not a node failure |
| **Cluster access through Entra ID only** | Local Kubernetes accounts are disabled, so every engineer signs in with their Azure identity and permissions | Needs Azure access set up for each engineer |
| **Every change through a pull request** | Main is what gets built and deployed, so it's protected: nothing merges without passing the quality gate and the image scan. Main is always releasable, and every change has a record of its checks | Slower for small changes like docs, and each PR costs a few pence in AI calls. As a solo project there's no second reviewer; in a team I'd also require an approval |
| **Scan on every PR, publish only from main** | Vulnerabilities block the merge, and only reviewed code becomes an image | The base image is patched at build time, so builds can differ slightly day to day. Distroless would reduce this but doesn't ship Python 3.12 |
| **Weekly CronJobs** | Keeps it simple and rebuilds the graph regularly | Since 10-Ks are annual, in production I'd trigger it on new filings instead, the way the alerts job already watches for 8-Ks |
| **Neo4j private, API with fixed queries** | Users only reach the graph through fixed, parameterised queries, never the database itself | The free Neo4j edition has no read-only users, so the protection is in the API |

### Application

| Choice | Why | Trade-off |
|---|---|---|
| **Golden dataset labelled by hand** | The AI can't reliably grade itself, so the answer key comes from a person. I labelled 5 filings before seeing the AI's output, so its answers couldn't influence mine | 5 filings give a rough score, not a guarantee. In production this needs domain experts and two labellers per filing |
| **The graph is rebuildable** | Neo4j's contents come from files in Git, so the refill Job recreates the graph after every deploy, with no AI calls | The Web investigator links aren't in Git, so they need a manual replay |
| **Alerts without AI** | Events come straight from the SEC and affected companies from the verified graph, so alerts add no new accuracy risk | Limited to companies with SEC filings |
| **Shared name rules** | Scoring and the graph use the same rules to match company names, so "TSMC" and "Taiwan Semiconductor" are one company in both | The alias list is maintained by hand |
| **Every relationship must quote its source** | A quote that isn't in the filing is rejected, so nothing reaches the graph without evidence | Catches invented relationships, not wrong ones with a real quote. That's what the golden dataset is for |

## Azure resources (Terraform)

All Azure resources are defined in Terraform in [infra/](infra/), as a few plain files rather than modules, since each is only built once:

- **Azure OpenAI** account and a `gpt-4.1-mini` deployment, pinned to version `2025-04-14` with auto-upgrade off, so the model only changes through a reviewed PR
- **GitHub login** identity with OIDC, limited to this repo's main branch and pull requests, with access to the AI account and the container registry ([github.tf](infra/github.tf))
- **Pipeline** identity for the CronJobs on AKS, with access to the AI account only ([pipeline.tf](infra/pipeline.tf))
- **Feed** storage account, with public read and its own upload identity, trusted only from main ([feed.tf](infra/feed.tf))
- **Key Vault** for the Neo4j password and the SEC user agent, read on the cluster by a read-only identity ([keyvault.tf](infra/keyvault.tf))

## Limitations

- Filings only name major customers and suppliers, and some hide them as "Customer A"
- Customers are disclosed more reliably than suppliers
- 5 golden filings give a rough score, not a guarantee
- The platform runs on a single node, so a node failure takes the site offline until AKS replaces it

## Run it locally

Prerequisites: Docker, an Azure login with access to the AI account (`az login`), the `NEO4J_*` settings and `SEC_USER_AGENT`.

```bash
docker run -d --name neo4j -p 127.0.0.1:7474:7474 -p 127.0.0.1:7687:7687 -e NEO4J_AUTH=neo4j/$NEO4J_PASSWORD neo4j:5.26
pip install -r requirements.txt
python app/extract.py && python app/verify.py && python app/score.py
python app/load.py
uvicorn api:app --app-dir app
```

Then open http://localhost:8000.

## Bringing the platform back up

Bring up the platform: [trackance-aks](https://github.com/sss-3333/trackance-aks) → Actions → **Terraform Apply**

1. Point the identities at the new cluster. The script writes the new OIDC issuer to `infra/terraform.tfvars` and applies only the federated credentials:
```bash
az aks get-credentials -g rg-trackance-aks -n aks-trackance-aks --overwrite-existing
./infra/sync-issuer.sh
```

2. Argo CD deploys everything else. Neo4j and the API read their secrets from Key Vault, and the refill Job fills the graph and the events. Wait for it:
```bash
kubectl -n golden-thread wait --for=condition=complete job/refill --timeout=15m
```

3. Commit the new issuer in `infra/terraform.tfvars` through a pull request, so the repo matches what's applied.

The site is then live at https://golden-thread.labs.trackance.co.uk.

The secrets only need setting once, since Key Vault outlives the cluster: `./infra/seed-secrets.sh` copies them from the cluster's `neo4j-auth` and `sec` secrets.

### 4. Restore the Web investigator links (Parallel's Web API)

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
- [x] Public JSON feed, written only from main
- [x] Automated rebuild: secrets from Key Vault, graph refilled by a Job
- [x] Agent identity on every record
- [x] Agent permission manifests checked in CI
- [ ] Network enforcement of agent hosts
- [ ] Agent actions sent to a SIEM (Elastic Security), with alerts
- [ ] Web investigator on a short-lived credential instead of a raw API key
