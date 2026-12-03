#!/bin/sh
# One-off: copy the app's secrets from the cluster's Kubernetes secrets into Key Vault. Values are never printed.
# Only the cluster is read, never shell variables, so a stray NEO4J_PASSWORD in a profile can't be copied by mistake.
set -eu
vault=kv-golden-thread
from_cluster() { kubectl -n golden-thread get secret "$1" -o "jsonpath={.data.$2}" | base64 -d; }
neo4j_password=$(from_cluster neo4j-auth NEO4J_PASSWORD)
sec_user_agent=$(from_cluster sec SEC_USER_AGENT)
[ -n "$neo4j_password" ] && [ -n "$sec_user_agent" ] || { echo "neo4j-auth or sec is missing or empty in the cluster" >&2; exit 1; }
az keyvault secret set --vault-name "$vault" --name neo4j-password --value "$neo4j_password" --output none
az keyvault secret set --vault-name "$vault" --name neo4j-auth --value "neo4j/$neo4j_password" --output none
az keyvault secret set --vault-name "$vault" --name sec-user-agent --value "$sec_user_agent" --output none
echo "Set neo4j-password, neo4j-auth and sec-user-agent in $vault"
