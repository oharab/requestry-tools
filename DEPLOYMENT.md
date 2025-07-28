# Requestry Cloud Run Deployment Guide

This guide explains how to deploy the Requestry Cloud Run native application using the automated deployment script.

## Prerequisites

1. **Google Cloud CLI** installed and authenticated
   ```bash
   gcloud auth login
   gcloud config set project YOUR_PROJECT_ID
   ```

2. **Docker** installed (for Cloud Build)

3. **Python dependencies** (if running locally)
   ```bash
   pip install python-dotenv
   ```

4. **Domain-Wide Delegation Service Account** with proper configuration
   - Create a service account with domain-wide delegation enabled
   - Download the service account JSON key file
   - Store it securely in Google Secret Manager
   - Configure delegation in Google Workspace Admin Console

## Quick Deployment

1. **Copy the environment template**
   ```bash
   cp .env.example .env
   ```

2. **Edit the .env file** with your configuration
   ```bash
   # Required variables
   GOOGLE_CLOUD_PROJECT=your-project-id
   REQUESTRY_URL=https://requestryadmin.barnsley.gov.uk/
   REQUESTRY_USERNAME=your_username
   REQUESTRY_PASSWORD=your_password
   GOOGLE_DRIVE_FOLDER_ID=your_drive_folder_id
   GOOGLE_USER_IMPERSONATE=user@domain.com
   ```

3. **Create the domain-wide delegation service account secret**
   ```bash
   gcloud secrets create requestry-service-account-key \
     --data-file=path/to/your/domain-delegation-service-account.json
   ```

4. **Run the deployment script**
   ```bash
   python deploy.py
   ```

### Automated/Non-Interactive Deployment

For CI/CD pipelines or automated deployments, set `DEPLOYMENT_NON_INTERACTIVE=true` in your `.env` file:

```bash
# Add to .env file
DEPLOYMENT_NON_INTERACTIVE=true

# Then run deployment (no prompts)
python deploy.py
```

This will:
- Skip confirmation prompts
- Automatically assign missing IAM roles
- Proceed with deployment without user interaction

## What the Script Does

The deployment script automatically:

1. ✅ **Loads configuration** from `.env` file
2. ✅ **Enables required APIs** (Cloud Run, Cloud Build, Secret Manager, etc.)
3. ✅ **Creates/verifies service account** with proper IAM roles
4. ✅ **Verifies permissions** for existing service accounts
5. ✅ **Creates/updates secrets** in Google Secret Manager
6. ✅ **Builds Docker image** using Cloud Build
7. ✅ **Deploys to Cloud Run** with proper configuration and service account
8. ✅ **Provides service URL** and next steps

## Service Account Configuration

The deployment uses **two different service accounts**:

### 1. Cloud Run Service Account (Automatic)
- **Purpose**: What the Cloud Run service runs as
- **Creation**: Automatically created by deployment script (or use existing)
- **Permissions**: Basic Cloud Run permissions (secrets, logging, monitoring)
- **Verification**: Script automatically verifies and assigns required permissions
- **Configuration**: Optional `SERVICE_ACCOUNT_EMAIL` in `.env`

### 2. Domain-Wide Delegation Service Account (Manual Setup Required)
- **Purpose**: Google Workspace API access (Sheets, Drive) with user impersonation
- **Creation**: Manual setup required
- **Permissions**: Google Workspace domain-wide delegation
- **Storage**: JSON key stored in Google Secret Manager
- **Configuration**: `SERVICE_ACCOUNT_KEY_SECRET` in `.env`

**Setup Steps for Domain-Wide Delegation:**
1. Create service account in Google Cloud Console
2. Enable "Google Workspace Domain-wide Delegation"
3. Download JSON key file
4. Configure delegation in Google Workspace Admin Console
5. Store JSON key in Secret Manager:
   ```bash
   gcloud secrets create requestry-service-account-key \
     --data-file=path/to/domain-delegation-service-account.json
   ```

### Permission Verification

When using an existing Cloud Run service account (via `SERVICE_ACCOUNT_EMAIL`), the script will:

1. **Verify the service account exists** in your project
2. **Check current IAM permissions** against required roles:
   - `roles/secretmanager.secretAccessor` - Access Secret Manager
   - `roles/logging.logWriter` - Write application logs  
   - `roles/monitoring.metricWriter` - Write metrics
3. **Prompt to assign missing roles** if any are missing
4. **Continue deployment** with verified permissions

**Example output:**
```
🔍 Verifying permissions for service account: my-sa@project.iam.gserviceaccount.com
✅ roles/secretmanager.secretAccessor
❌ roles/logging.logWriter - MISSING
❌ roles/monitoring.metricWriter - MISSING

🔧 Missing permissions detected. Attempting to assign required roles...
❓ Assign missing IAM roles to the service account? (y/N):
```

## Configuration Options

### Required Environment Variables
- `GOOGLE_CLOUD_PROJECT`: Your Google Cloud project ID
- `REQUESTRY_URL`: Target scraping URL
- `REQUESTRY_USERNAME`: Login username
- `REQUESTRY_PASSWORD`: Login password
- `GOOGLE_DRIVE_FOLDER_ID`: Target Google Drive folder
- `GOOGLE_USER_IMPERSONATE`: User email for impersonation

### Optional Environment Variables
- `GOOGLE_SHEETS_TITLE`: Base title for spreadsheets (default: "Requestry_Data")
- `CLOUD_RUN_SERVICE_NAME`: Service name (default: "requestry-scraper")
- `CLOUD_RUN_REGION`: Deployment region (default: "europe-west2")
- `CLOUD_RUN_MEMORY`: Memory allocation (default: "1Gi")
- `CLOUD_RUN_CPU`: CPU allocation (default: "1")
- `CLOUD_RUN_TIMEOUT`: Request timeout (default: "900")
- `CLOUD_RUN_CONCURRENCY`: Max concurrent requests (default: "10")
- `SERVICE_ACCOUNT_EMAIL`: Custom service account email (optional - will be created if not provided)
- `DEPLOYMENT_NON_INTERACTIVE`: Set to "true" for automated deployments (skips user prompts)

## Post-Deployment

After successful deployment, you can:

1. **Access the web interface** at the provided service URL
2. **Set up automated scheduling** with Cloud Scheduler:
   ```bash
   gcloud scheduler jobs create http requestry-daily \
     --schedule='0 9 * * *' \
     --uri='https://your-service-url' \
     --http-method=POST \
     --time-zone='Europe/London'
   ```

3. **Monitor logs** in Google Cloud Console:
   ```bash
   gcloud run services logs read requestry-scraper \
     --region=europe-west2 --limit=50
   ```

## Security Features

- 🔐 **Passwords stored in Secret Manager** (not environment variables)
- 🔐 **Service account key mounted as file** (not in environment)
- 🔐 **Dedicated service account** with minimal required permissions
- 🔐 **Automatic IAM role assignment** for secure operation
- 🔐 **No sensitive data in container image**
- 🔐 **Domain-wide delegation** for proper Google Workspace integration

## Troubleshooting

### Common Issues

1. **API not enabled**
   ```bash
   gcloud services enable run.googleapis.com cloudbuild.googleapis.com
   ```

2. **Insufficient permissions**
   ```bash
   gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
     --member="user:your-email@domain.com" \
     --role="roles/run.admin"
   ```

3. **Secret not found**
   ```bash
   gcloud secrets create requestry-service-account-key \
     --data-file=path/to/service-account.json
   ```

4. **Environment variable type conflicts**
   ```
   ERROR: Cannot update environment variable [VARIABLE_NAME] to string literal 
   because it has already been set with a different type.
   ```
   **Solution**: The deployment script uses service deletion and recreation:
   - Deletes existing Cloud Run service completely
   - Waits for deletion to propagate (5 seconds)
   - Creates fresh service with all environment variables as string literals
   - This ensures a completely clean state and prevents type conflicts

5. **Domain-wide delegation issues**
   - Verify service account has domain-wide delegation enabled
   - Check Google Workspace Admin Console delegation settings
   - Ensure correct scopes are configured

### Manual Deployment Commands

If you prefer manual deployment:

```bash
# Build image
gcloud builds submit --tag gcr.io/YOUR_PROJECT_ID/requestry-scraper

# Deploy to Cloud Run
gcloud run deploy requestry-scraper \
  --image gcr.io/YOUR_PROJECT_ID/requestry-scraper \
  --region europe-west2 \
  --allow-unauthenticated \
  --memory 1Gi \
  --cpu 1 \
  --timeout 900 \
  --set-env-vars "REQUESTRY_URL=https://requestryadmin.barnsley.gov.uk/,GOOGLE_DRIVE_FOLDER_ID=your_folder_id" \
  --update-secrets "/etc/secrets/credentials.json=requestry-service-account-key:latest,REQUESTRY_PASSWORD=requestry-scraper-password:latest"
```

## Support

For issues with deployment:
1. Check the deployment script output for specific error messages
2. Verify all prerequisites are met
3. Check Google Cloud Console for service logs
4. Ensure all required APIs are enabled