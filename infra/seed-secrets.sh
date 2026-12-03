#!/bin/sh
# One-off: copy the app's secrets into Key Vault. Values are read from the environment, or from the
# cluster's existing Kubernetes secrets if not set, and are never printed.
set -eu
vault=kv-golden-thread
from_cluster() { kubectl -n golden-thread get secret "$1" -o "jsonpath={.data.$2}" | base64 -d; }
NEO4J_PASSWORD=${NEO4J_PASSWORD:-$(from_cluster neo4j-auth NEO4J_PASSWORD)}
SEC_USER_AGENT=${SEC_USER_AGENT:-$(from_cluster sec SEC_USER_AGENT)}
az keyvault secret set --vault-name "$vault" --name neo4j-password --value "$NEO4J_PASSWORD" --output none
az keyvault secret set --vault-name "$vault" --name neo4j-auth --value "neo4j/$NEO4J_PASSWORD" --output none
az keyvault secret set --vault-name "$vault" --name sec-user-agent --value "$SEC_USER_AGENT" --output none
echo "Set neo4j-password, neo4j-auth and sec-user-agent in $vault"
