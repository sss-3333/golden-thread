# Public JSON feed of published findings. The data is public, so blobs are readable without signing in.
resource "azurerm_storage_account" "feed" {
  name                            = "goldenthreadfeed"
  resource_group_name             = azurerm_resource_group.ai.name
  location                        = azurerm_resource_group.ai.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  min_tls_version                 = "TLS1_2"
  allow_nested_items_to_be_public = true

  blob_properties {
    cors_rule {
      allowed_origins    = ["*"]
      allowed_methods    = ["GET", "HEAD"]
      allowed_headers    = ["*"]
      exposed_headers    = ["*"]
      max_age_in_seconds = 3600
    }
  }
}

resource "azurerm_storage_container" "feed" {
  name                  = "feed"
  storage_account_id    = azurerm_storage_account.feed.id
  container_access_type = "blob"
}

# A separate identity uploads the feed, trusted only for runs on main, so pull requests can't write to it.
resource "azurerm_user_assigned_identity" "feed" {
  name                = "id-golden-thread-feed"
  location            = azurerm_resource_group.ai.location
  resource_group_name = azurerm_resource_group.ai.name
}

resource "azurerm_federated_identity_credential" "feed_main" {
  name                      = "github-main"
  user_assigned_identity_id = azurerm_user_assigned_identity.feed.id
  audience                  = ["api://AzureADTokenExchange"]
  issuer                    = "https://token.actions.githubusercontent.com"
  subject                   = "${local.github_repo}:ref:refs/heads/main"
}

resource "azurerm_role_assignment" "feed_upload" {
  scope                = azurerm_storage_account.feed.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_user_assigned_identity.feed.principal_id
}

output "feed_client_id" {
  value = azurerm_user_assigned_identity.feed.client_id
}

output "feed_url" {
  value = "${azurerm_storage_account.feed.primary_blob_endpoint}${azurerm_storage_container.feed.name}/v1/"
}
