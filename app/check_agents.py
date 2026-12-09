"""Fail if Kubernetes or Terraform gives an agent more than agents.yaml declares."""
import re
import sys
from pathlib import Path

import yaml

MANIFEST = yaml.safe_load(Path("agents.yaml").read_text())
problems = []

# Kubernetes: every workload must be declared, run as its declared service account and use only its declared secrets.
declared = {agent["workload"]: (name, agent) for name, agent in MANIFEST["agents"].items()}
for path in sorted(Path("gitops").glob("*.yaml")):
    for doc in yaml.safe_load_all(path.read_text()):
        if not doc or doc["kind"] not in ("Deployment", "StatefulSet", "Job", "CronJob"):
            continue
        workload = f"{doc['kind']}/{doc['metadata']['name']}"
        spec = doc["spec"]["jobTemplate"]["spec"] if doc["kind"] == "CronJob" else doc["spec"]
        pod = spec["template"]["spec"]
        if workload not in declared:
            problems.append(f"{workload} in {path} isn't declared in agents.yaml")
            continue
        name, agent = declared[workload]
        account = pod.get("serviceAccountName", "default")
        if account != agent["service_account"]:
            problems.append(f"{name}: runs as service account {account}, agents.yaml says {agent['service_account']}")
        used = {env["valueFrom"]["secretKeyRef"]["name"]
                for container in pod["containers"] for env in container.get("env", [])
                if "secretKeyRef" in env.get("valueFrom", {})}
        for secret in sorted(used - set(agent["secrets"])):
            problems.append(f"{name}: uses secret {secret}, which agents.yaml doesn't allow")

# Terraform: each Azure identity may only hold the roles declared for it.
for path in sorted(Path("infra").glob("*.tf")):
    for block in re.findall(r'resource "azurerm_role_assignment" "\w+" \{(.*?)\n\}', path.read_text(), re.S):
        role = re.search(r'role_definition_name\s*=\s*"([^"]+)"', block).group(1)
        identity = re.search(r"azurerm_user_assigned_identity\.(\w+)\.principal_id", block)
        if not identity:
            continue  # assigned to a person (whoever runs Terraform), not an agent
        if role not in MANIFEST["identities"].get(identity.group(1), []):
            problems.append(f"identity {identity.group(1)}: has role {role} in {path}, which agents.yaml doesn't allow")

for problem in problems:
    print(f"FAIL  {problem}")
print(f"{len(problems)} problem(s)" if problems else "Every agent is within what agents.yaml declares")
sys.exit(1 if problems else 0)