#!/bin/sh
# Point the AKS workload identities at the current cluster. Its OIDC issuer changes whenever AKS is rebuilt.
# Only the federated credentials are applied, so other pending Terraform changes are never picked up here.
set -eu
cd "$(dirname "$0")"
issuer=$(az aks show -g rg-trackance-aks -n aks-trackance-aks --query oidcIssuerProfile.issuerUrl -o tsv)
echo "aks_oidc_issuer = \"$issuer\"" > terraform.tfvars
echo "AKS OIDC issuer: $issuer"
terraform init -input=false >/dev/null
terraform apply -input=false \
  -target=azurerm_federated_identity_credential.pipeline \
  -target=azurerm_federated_identity_credential.secrets
