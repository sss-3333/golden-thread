# The app's secrets live in Key Vault; the cluster reads them with the Key Vault CSI driver and workload identity.
# Terraform manages the vault and who can read it. The secret values are set once with infra/seed-secrets.sh,
# so they never appear in Terraform state or in Git.
data "azurerm_client_config" "current" {}

resource "azurerm_key_vault" "app" {
  name                       = "kv-golden-thread"
  location                   = azurerm_resource_group.ai.location
  resource_group_name        = azurerm_resource_group.ai.name
  tenant_id                  = data.azurerm_client_config.current.tenant_id
  sku_name                   = "standard"
  rbac_authorization_enabled = true
  soft_delete_retention_days = 7
}

# Whoever runs Terraform can set the secret values.
resource "azurerm_role_assignment" "secrets_officer" {
  scope                = azurerm_key_vault.app.id
  role_definition_name = "Key Vault Secrets Officer"
  principal_id         = data.azurerm_client_config.current.object_id
}

# A read-only identity for the pods that mount the secrets (Neo4j and the API). It can't call Azure OpenAI.
resource "azurerm_user_assigned_identity" "secrets" {
  name                = "id-golden-thread-secrets"
  location            = azurerm_resource_group.ai.location
  resource_group_name = azurerm_resource_group.ai.name
}

resource "azurerm_role_assignment" "secrets_reader" {
  scope                = azurerm_key_vault.app.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_user_assigned_identity.secrets.principal_id
}

resource "azurerm_federated_identity_credential" "secrets" {
  count                     = var.aks_oidc_issuer == "" ? 0 : 1
  name                      = "aks-app"
  user_assigned_identity_id = azurerm_user_assigned_identity.secrets.id
  audience                  = ["api://AzureADTokenExchange"]
  issuer                    = var.aks_oidc_issuer
  subject                   = "system:serviceaccount:golden-thread:app"
}

output "key_vault_name" {
  value = azurerm_key_vault.app.name
}

output "secrets_client_id" {
  value = azurerm_user_assigned_identity.secrets.client_id
}

output "tenant_id" {
  value = data.azurerm_client_config.current.tenant_id
}
