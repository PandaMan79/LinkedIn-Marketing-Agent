# Setup Guide

This guide walks you through deploying the LinkedIn Marketing Agent workflow to your own Azure environment.

---

## Prerequisites

### 1. Azure Resources
- **Azure subscription** with permission to create resources
- **Azure Key Vault** for secrets storage
- **Microsoft 365 account** with OneDrive and Microsoft Graph API access
- **Python 3.12** installed locally for development and testing

### 2. External Services
- **Anthropic API key** — sign up at [console.anthropic.com](https://console.anthropic.com)
- **LinkedIn Developer App** — register at [developer.linkedin.com](https://www.linkedin.com/developers/)
  - Required products: **Share on LinkedIn** (Default Tier) and **Sign In with LinkedIn using OpenID Connect** (Standard Tier)
  - Generate OAuth 2.0 access token with `w_member_social` and `openid` scopes
  - Retrieve your person URN via `GET https://api.linkedin.com/v2/userinfo`

### 3. OneDrive Folder Structure
Create the following folders in your OneDrive:
```
/Marketing Agent
  ├── /drafts
  ├── /approved
  ├── /published
  └── /feedback
```

Store your `CLAUDE.md` system prompt and `content-calendar_2026.md` in `/Marketing Agent/`.

---

## Step 1: Clone and Configure

```bash
git clone https://github.com/YourOrg/linkedin-marketing-agent.git
cd linkedin-marketing-agent
cd azure_function
```

Copy the template configuration:
```bash
cp local.settings.json.template local.settings.json
```

Edit `local.settings.json` and replace placeholders:
```json
{
  "IsEncrypted": false,
  "Values": {
    "AzureWebJobsStorage": "UseDevelopmentStorage=true",
    "FUNCTIONS_WORKER_RUNTIME": "python",
    "KEY_VAULT_URL": "https://<YOUR_KEY_VAULT_NAME>.vault.azure.net/",
    "NOTIFICATION_EMAIL": "your-email@example.com",
    "ONEDRIVE_BASE_PATH": "/Marketing Agent",
    "GRAPH_USER_EMAIL": "your-email@example.com"
  }
}
```

---

## Step 2: Azure Key Vault — Store Secrets

Create an Azure Key Vault:
```bash
az keyvault create \
  --name <YOUR_KEY_VAULT_NAME> \
  --resource-group <YOUR_RESOURCE_GROUP> \
  --location <YOUR_LOCATION>
```

Store the eight required secrets:
```bash
# Anthropic API
az keyvault secret set --vault-name <YOUR_KEY_VAULT_NAME> --name anthropic-api-key --value "<YOUR_API_KEY>"

# Microsoft Graph (create an app registration in Azure AD first)
az keyvault secret set --vault-name <YOUR_KEY_VAULT_NAME> --name graph-client-id --value "<YOUR_CLIENT_ID>"
az keyvault secret set --vault-name <YOUR_KEY_VAULT_NAME> --name graph-tenant-id --value "<YOUR_TENANT_ID>"
az keyvault secret set --vault-name <YOUR_KEY_VAULT_NAME> --name graph-client-secret --value "<YOUR_CLIENT_SECRET>"

# LinkedIn API
az keyvault secret set --vault-name <YOUR_KEY_VAULT_NAME> --name linkedin-client-id --value "<YOUR_CLIENT_ID>"
az keyvault secret set --vault-name <YOUR_KEY_VAULT_NAME> --name linkedin-client-secret --value "<YOUR_CLIENT_SECRET>"
az keyvault secret set --vault-name <YOUR_KEY_VAULT_NAME> --name linkedin-access-token --value "<YOUR_ACCESS_TOKEN>"
az keyvault secret set --vault-name <YOUR_KEY_VAULT_NAME> --name linkedin-person-urn --value "urn:li:person:XXXXXXXXXX"
```

---

## Step 3: Microsoft Graph App Registration

1. Go to [Azure Portal > Azure Active Directory > App registrations](https://portal.azure.com/#blade/Microsoft_AAD_IAM/ActiveDirectoryMenuBlade/RegisteredApps)
2. Click **New registration**
3. Name: `LinkedIn Marketing Agent`
4. Supported account types: **Single tenant**
5. Click **Register**
6. Note the **Application (client) ID** and **Directory (tenant) ID**
7. Go to **Certificates & secrets** → **New client secret** → Copy the value immediately
8. Go to **API permissions** → **Add a permission** → **Microsoft Graph** → **Application permissions**
9. Add these permissions:
   - `Files.ReadWrite.All` (OneDrive access)
   - `Mail.Send` (email notifications)
10. Click **Grant admin consent**

---

## Step 4: Local Development Setup

Install Python dependencies:
```bash
cd azure_function
python3.12 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Install Azure Functions Core Tools:
```bash
# macOS
brew install azure-functions-core-tools@4

# Windows
npm install -g azure-functions-core-tools@4
```

Test locally:
```bash
func start
```

The Draft Generator will trigger on Monday/Tuesday/Wednesday at 07:00 UTC (09:00 SAST).  
The Publisher will poll hourly from 07:00–14:00 UTC (09:00–16:00 SAST) on Wednesday/Thursday/Friday.

---

## Step 5: Deploy to Azure

Create a Function App:
```bash
az functionapp create \
  --name <YOUR_FUNCTION_APP_NAME> \
  --resource-group <YOUR_RESOURCE_GROUP> \
  --consumption-plan-location <YOUR_LOCATION> \
  --runtime python \
  --runtime-version 3.12 \
  --storage-account <YOUR_STORAGE_ACCOUNT> \
  --os-type Linux
```

Enable Managed Identity:
```bash
az functionapp identity assign \
  --name <YOUR_FUNCTION_APP_NAME> \
  --resource-group <YOUR_RESOURCE_GROUP>
```

Grant the Function App access to Key Vault:
```bash
PRINCIPAL_ID=$(az functionapp identity show \
  --name <YOUR_FUNCTION_APP_NAME> \
  --resource-group <YOUR_RESOURCE_GROUP> \
  --query principalId -o tsv)

az keyvault set-policy \
  --name <YOUR_KEY_VAULT_NAME> \
  --object-id $PRINCIPAL_ID \
  --secret-permissions get list
```

Configure application settings:
```bash
az functionapp config appsettings set \
  --name <YOUR_FUNCTION_APP_NAME> \
  --resource-group <YOUR_RESOURCE_GROUP> \
  --settings \
    KEY_VAULT_URL="https://<YOUR_KEY_VAULT_NAME>.vault.azure.net/" \
    NOTIFICATION_EMAIL="your-email@example.com" \
    ONEDRIVE_BASE_PATH="/Marketing Agent" \
    GRAPH_USER_EMAIL="your-email@example.com"
```

Deploy the function:
```bash
func azure functionapp publish <YOUR_FUNCTION_APP_NAME>
```

---

## Step 6: Verify Deployment

1. Check that both functions are registered in the Azure Portal:
   - `draft_generator` — Timer trigger (Mon/Tue/Wed at 07:00 UTC)
   - `publisher` — Timer trigger (Wed/Thu/Fri hourly 07:00–14:00 UTC)

2. Monitor logs in the portal or via CLI:
```bash
func azure functionapp logstream <YOUR_FUNCTION_APP_NAME>
```

3. **End-to-end test:**
   - Manually trigger `draft_generator` via the portal
   - Check `/drafts/` in OneDrive for the generated file
   - Move the file to `/approved/`
   - Manually trigger `publisher` via the portal
   - Verify LinkedIn post and email confirmation

---

## Step 7: LinkedIn Token Renewal

LinkedIn access tokens expire every **60 days**. Set a calendar reminder to renew every **55 days**.

Renewal steps:
1. Go to [LinkedIn OAuth Tools](https://www.linkedin.com/developers/tools/oauth)
2. Generate a new access token with scopes: `w_member_social`, `openid`
3. Update Key Vault:
```bash
az keyvault secret set \
  --vault-name <YOUR_KEY_VAULT_NAME> \
  --name linkedin-access-token \
  --value "<NEW_ACCESS_TOKEN>"
```

The Publisher function will alert you via email if it detects a `401 Unauthorized` response.

---

## Step 8: Content Calendar

Maintain a `content-calendar_2026.md` file in `/Marketing Agent/` with this format:

```markdown
| # | Date            | Day       | Time SAST | Theme                                                 |
|---|-----------------|-----------|-----------|-------------------------------------------------------|
| 1 | 3 July 2026     | Wednesday | 10:00     | Data governance as the foundation for AI readiness    |
| 2 | 10 July 2026    | Thursday  | 11:00     | How data strategy connects to overall business strategy |
| 3 | 17 July 2026    | Friday    | 14:00     | AI integration in consulting practice                 |
```

The Draft Generator reads this file 48 hours before each scheduled post to generate a draft.

---

## Troubleshooting

**Draft Generator not firing:**
- Verify timer trigger CRON expression in `function_app.py`
- Check Function App timezone is set to UTC
- Review Application Insights logs for errors

**Publisher not posting:**
- Confirm file is in `/approved/` with correct `publish_date` frontmatter
- Check LinkedIn token validity: `az keyvault secret show --vault-name <YOUR_KEY_VAULT_NAME> --name linkedin-access-token`
- Review 7-day gap enforcement in logs

**Email notifications not sending:**
- Verify Microsoft Graph app permissions include `Mail.Send`
- Confirm admin consent was granted
- Check `NOTIFICATION_EMAIL` and `GRAPH_USER_EMAIL` settings

**OneDrive file access denied:**
- Verify Microsoft Graph app permissions include `Files.ReadWrite.All`
- Confirm `ONEDRIVE_BASE_PATH` matches your folder structure
- Ensure `GRAPH_USER_EMAIL` is correct

---

## Cost Estimation

| Component | Monthly cost (USD) |
|-----------|-------------------|
| Azure Functions (Consumption plan) | < $0.50 |
| Azure Key Vault | ~$0.00 |
| Anthropic Claude API (3 posts/month) | < $2.00 |
| Microsoft Graph API (M365 license) | $0 (existing subscription) |
| **Total** | **< $3.00/month** |

---

## Next Steps

- Review [ARCHITECTURE.md](../ARCHITECTURE.md) for workflow design details
- Read [CLAUDE.md](../CLAUDE.md) to understand content strategy and voice
- See [UPDATE-GUIDE.md](../UPDATE-GUIDE.md) for maintaining this showcase repository

---

**Questions or issues?**  
This is a proof-of-concept showcase. For production use, review the code, test thoroughly, and adapt to your security requirements.

Built by **Integrand BI** with **Claude (Anthropic)**  
https://integrand.co.za
