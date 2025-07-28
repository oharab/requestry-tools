# Google Cloud Deployment Guide

This guide explains how to deploy the Requestry scraper to Google Cloud Platform (GCP). The application provides both a web interface for manual runs and API endpoints for automated scheduling.

> **📋 Note**: This application supports both local development and cloud deployment. The cloud deployment automatically uses Google Sheets export, while local development supports both Excel and Google Sheets output.

## Overview

The Requestry scraper can be deployed to Google Cloud using:
- **Cloud Run** (Recommended for web interface and scheduled jobs with automatic scaling)

### Application Features

- **🌐 Web Interface**: User-friendly HTML form for manual scraper runs
- **🔗 API Endpoints**: RESTful endpoints for programmatic access
- **📊 Google Sheets Integration**: Automatic export to Google Sheets in cloud environment
- **⚡ Concurrent Processing**: Configurable worker threads for faster data processing
- **📈 Diff Tracking**: Built-in change detection and audit trails
- **🔒 Secure Authentication**: Uses Google Cloud service accounts with domain-wide delegation

## Prerequisites

1. **Google Cloud Project**: Create a GCP project with billing enabled
2. **APIs Enabled**: Enable the following APIs:
   - Google Sheets API
   - Google Drive API
   - Cloud Run API
   - IAM Service Account Credentials API (for impersonation)
3. **Google Workspace Admin Access**: Required for domain-wide delegation setup

## Setup Steps

### 1. Create Service Account

```bash
# Create a service account for the scraper
gcloud iam service-accounts create requestry-scraper \
    --display-name="Requestry Scraper Service Account" \
    --description="Service account for Requestry scraper with Google Sheets access"

# Get the service account email
SERVICE_ACCOUNT_EMAIL=$(gcloud iam service-accounts list \
    --filter="displayName:Requestry Scraper Service Account" \
    --format="value(email)")

echo "Service Account Email: $SERVICE_ACCOUNT_EMAIL"

# Grant your user account permission to impersonate the service account (for CLI testing)
gcloud iam service-accounts add-iam-policy-binding $SERVICE_ACCOUNT_EMAIL \
    --member="user:$(gcloud auth list --filter=status:ACTIVE --format='value(account)')" \
    --role="roles/iam.serviceAccountTokenCreator"

echo "✅ Service account created and impersonation permissions granted"
echo "📧 Service account: $SERVICE_ACCOUNT_EMAIL"
echo "👤 Your account: $(gcloud auth list --filter=status:ACTIVE --format='value(account)')"

# Note: We don't create JSON keys for Cloud Run deployment (more secure)
# Keys are only needed for local development
```

### 2. Enable Domain-Wide Delegation (For User Impersonation)

If you want the scraper to create files as a specific user (recommended for organization):

#### Step 2a: Enable Domain-Wide Delegation

Domain-wide delegation must be enabled through the Google Cloud Console:

1. **Go to Google Cloud Console**: [IAM & Admin > Service Accounts](https://console.cloud.google.com/iam-admin/serviceaccounts)
2. **Find your service account** and click on it
3. **Go to the "Details" tab**
4. **Click "Advanced settings"**
5. **Check "Enable Google Workspace Domain-wide Delegation"**
6. **Save the changes**

```bash
# Get the Client ID for Google Workspace Admin Console setup
OAUTH2_CLIENT_ID=$(gcloud iam service-accounts describe $SERVICE_ACCOUNT_EMAIL \
    --format="value(oauth2ClientId)")

echo "OAuth2 Client ID for domain delegation: $OAUTH2_CLIENT_ID"
echo "Use this Client ID in the Google Workspace Admin Console (next step)"
```

#### Step 2b: Configure in Google Workspace Admin Console

1. Go to [Google Admin Console](https://admin.google.com/)
2. Navigate to **Security > API controls > Domain-wide delegation**
3. Click **Add new** and enter:
   - **Client ID**: `$OAUTH2_CLIENT_ID` (from above)
   - **OAuth Scopes**: 
     ```
     https://www.googleapis.com/auth/spreadsheets,https://www.googleapis.com/auth/drive
     ```
4. Click **Authorize**

#### Step 2c: Verify Domain-Wide Delegation

```bash
# Check if domain-wide delegation is enabled
gcloud iam service-accounts describe $SERVICE_ACCOUNT_EMAIL \
    --format="value(domainWideDelegationEnabled)"

# Should return: true (if enabled successfully)
# If it returns empty/false, repeat Step 2a in the Console
```

### 3. Create Google Drive Folder

1. Create a folder in Google Drive for your exports
2. **If using impersonation**: The impersonated user must have access to this folder
3. **If not using impersonation**: Share the folder with the service account email (with Editor permissions)
4. Copy the folder ID from the URL: `https://drive.google.com/drive/folders/FOLDER_ID`

### 4. Environment Variables

#### Environment Variables (Cloud Run Deployment):

The application uses environment variables as defaults for the web interface and fallbacks for the API. Users can override these through the web form or API parameters.

```bash
# Required for scraping (used as defaults in web interface)
REQUESTRY_URL=https://requestryadmin.barnsley.gov.uk/
REQUESTRY_USERNAME=your_username
REQUESTRY_PASSWORD=your_password

# Required for Google Sheets export
GOOGLE_APPLICATION_CREDENTIALS=/etc/secrets/credentials.json  # Path to service account JSON
GOOGLE_DRIVE_FOLDER_ID=your_folder_id
GOOGLE_SHEETS_TITLE=Requestry_Data

# Required: User impersonation (strongly recommended for proper file ownership)
GOOGLE_USER_IMPERSONATE=user@yourdomain.com

# Project ID (automatically set in Cloud Run)
GOOGLE_CLOUD_PROJECT=your-project-id

# Notes:
# - Web interface allows users to override these defaults
# - API endpoints can accept parameters via form data or query parameters
# - Cloud Run automatically uses the attached service account
# - Google Sheets export is automatic in cloud environment
```

#### Local Development Environment Variables:

For local development and testing:

```bash
# Required for local development
REQUESTRY_URL=https://requestryadmin.barnsley.gov.uk/
REQUESTRY_USERNAME=your_username
REQUESTRY_PASSWORD=your_password

# Required for Google Sheets (local development only)
GOOGLE_SHEETS_CREDENTIALS_PATH=./requestry-credentials.json
GOOGLE_DRIVE_FOLDER_ID=your_folder_id
GOOGLE_SHEETS_TITLE=Requestry_Data
GOOGLE_USER_IMPERSONATE=user@yourdomain.com
GOOGLE_CLOUD_PROJECT=your-project-id

# Optional configuration
ENABLE_DIFF_TRACKING=true
ENABLE_FIELD_LEVEL_TRACKING=true
ENABLE_PARQUET_CACHE=false
```

## Cloud Run Deployment

Cloud Run provides both web interface access and API endpoints for scheduled jobs.

### Web Interface Access

After deployment, users can access the scraper through a web browser:
- **GET `/`**: User-friendly HTML form for configuring and running the scraper
- **POST `/`**: API endpoint for programmatic access
- **GET `/health`**: Health check endpoint

### 1. Dockerfile

The project includes a secure Dockerfile:

```dockerfile
FROM python:3.13-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy and install Python dependencies
COPY pyproject.toml ./
COPY src/ ./src/
RUN pip install --no-cache-dir -e .

# Set environment variables for Cloud Run
ENV PYTHONUNBUFFERED=1
ENV PORT=8080

# Default command runs the web service for Cloud Run
CMD ["python", "-c", "from requestry.web_service import run_server; run_server()"]

# For direct CLI usage (alternative):
# docker run image requestry --url ... --username ... --password ... --credentials-file ...
```

**Security Features:**
- ✅ No credentials stored in container image
- ✅ Uses Cloud Run's attached service account
- ✅ Supports both web interface and API access
- ✅ Environment variable configuration with form overrides

### 2. Enable Required APIs

```bash
# Enable required Google Cloud APIs
gcloud services enable run.googleapis.com
gcloud services enable cloudbuild.googleapis.com
gcloud services enable cloudscheduler.googleapis.com
gcloud services enable sheets.googleapis.com
gcloud services enable drive.googleapis.com
gcloud services enable secretmanager.googleapis.com
```

### 3. Setup Google Secret Manager (Recommended)

Store the service account credentials securely:

```bash
# Create secret for service account credentials
gcloud secrets create requestry-credentials \
    --data-file=./requestry-credentials.json

# Grant the service account access to the secret
gcloud secrets add-iam-policy-binding requestry-credentials \
    --member="serviceAccount:$SERVICE_ACCOUNT_EMAIL" \
    --role="roles/secretmanager.secretAccessor"

# Store other sensitive data
echo -n "your_password" | gcloud secrets create requestry-password --data-file=-
echo -n "your_username" | gcloud secrets create requestry-username --data-file=-
```

### 4. Build and Deploy

#### Option A: Using Secret Manager (Recommended)

```bash
# Set your project ID
PROJECT_ID="your-project-id"
REGION="europe-west2"

# Build the container using Cloud Build
gcloud builds submit --tag gcr.io/$PROJECT_ID/requestry

# Deploy to Cloud Run with secret mounting
gcloud run deploy requestry-scraper \
    --image gcr.io/$PROJECT_ID/requestry \
    --service-account $SERVICE_ACCOUNT_EMAIL \
    --region $REGION \
    --timeout 900 \
    --memory 1Gi \
    --cpu 1 \
    --allow-unauthenticated \
    --set-secrets="/etc/secrets/credentials.json=requestry-credentials:latest" \
    --set-env-vars="REQUESTRY_URL=https://requestryadmin.barnsley.gov.uk/,GOOGLE_DRIVE_FOLDER_ID=$GOOGLE_DRIVE_FOLDER_ID,GOOGLE_SHEETS_TITLE=Requestry_Data,GOOGLE_USER_IMPERSONATE=$GOOGLE_USER_IMPERSONATE,GOOGLE_CLOUD_PROJECT=$PROJECT_ID" \
    --set-secrets="REQUESTRY_USERNAME=requestry-username:latest,REQUESTRY_PASSWORD=requestry-password:latest"

# Get the service URL
SERVICE_URL=$(gcloud run services describe requestry-scraper \
    --region=$REGION \
    --format="value(status.url)")

echo "🚀 Service deployed at: $SERVICE_URL"
echo "🌐 Access web interface: $SERVICE_URL"
echo "🔗 API endpoint: $SERVICE_URL (POST)"
echo "❤️ Health check: $SERVICE_URL/health"
```

#### Option B: Using Environment Variables (Less Secure)

```bash
# Build and deploy with environment variables only
gcloud builds submit --tag gcr.io/$PROJECT_ID/requestry

gcloud run deploy requestry-scraper \
    --image gcr.io/$PROJECT_ID/requestry \
    --service-account $SERVICE_ACCOUNT_EMAIL \
    --region $REGION \
    --timeout 900 \
    --memory 1Gi \
    --cpu 1 \
    --allow-unauthenticated \
    --set-env-vars="REQUESTRY_URL=https://requestryadmin.barnsley.gov.uk/,REQUESTRY_USERNAME=$REQUESTRY_USERNAME,REQUESTRY_PASSWORD=$REQUESTRY_PASSWORD,GOOGLE_DRIVE_FOLDER_ID=$GOOGLE_DRIVE_FOLDER_ID,GOOGLE_SHEETS_TITLE=Requestry_Data,GOOGLE_USER_IMPERSONATE=$GOOGLE_USER_IMPERSONATE,GOOGLE_CLOUD_PROJECT=$PROJECT_ID,GOOGLE_APPLICATION_CREDENTIALS=/tmp/credentials.json"

echo "⚠️  Using environment variables for credentials (less secure)"
```

### 5. Test the Deployment

After deployment, test both the web interface and API:

```bash
# Test health endpoint
curl $SERVICE_URL/health

# Test web interface (should return HTML)
curl $SERVICE_URL

# Test API endpoint with form data
curl -X POST $SERVICE_URL \
    -H "Content-Type: application/x-www-form-urlencoded" \
    -d "dry_run=on&workers=3&log_level=DEBUG"

# Test API endpoint with query parameters (backward compatibility)
curl -X POST "$SERVICE_URL?dry_run=true&workers=3&log_level=DEBUG"
```

## Redeploying After Changes

### Quick Redeployment

For code changes, rebuild and redeploy:

```bash
# Set your variables
PROJECT_ID="your-project-id"
REGION="europe-west2"

# Rebuild and redeploy in one command
gcloud builds submit --tag gcr.io/$PROJECT_ID/requestry && \
gcloud run deploy requestry-scraper \
    --image gcr.io/$PROJECT_ID/requestry \
    --region $REGION

echo "✅ Redeployment complete!"
```

### Update Environment Variables Only

To update environment variables without rebuilding:

```bash
# Update specific environment variables
gcloud run services update requestry-scraper \
    --region $REGION \
    --set-env-vars="GOOGLE_SHEETS_TITLE=New_Title,GOOGLE_DRIVE_FOLDER_ID=new_folder_id"

# Add new environment variables
gcloud run services update requestry-scraper \
    --region $REGION \
    --set-env-vars="NEW_VAR=new_value"

# Remove environment variables
gcloud run services update requestry-scraper \
    --region $REGION \
    --remove-env-vars="OLD_VAR"
```

### Update Secrets

To update secrets in Secret Manager:

```bash
# Update service account credentials
gcloud secrets versions add requestry-credentials \
    --data-file=./new-requestry-credentials.json

# Update password
echo -n "new_password" | gcloud secrets versions add requestry-password --data-file=-

# The Cloud Run service will automatically use the latest secret version
echo "✅ Secrets updated - restart service to pick up changes"

# Force restart to pick up new secrets immediately
gcloud run services update requestry-scraper \
    --region $REGION \
    --cpu 1  # This forces a restart
```

### Resource Updates

Update memory, CPU, or timeout settings:

```bash
# Increase memory and timeout for large datasets
gcloud run services update requestry-scraper \
    --region $REGION \
    --memory 2Gi \
    --timeout 1200 \
    --cpu 2

# Scale down for cost optimization
gcloud run services update requestry-scraper \
    --region $REGION \
    --memory 512Mi \
    --timeout 600 \
    --cpu 1
```

### Development Workflow

For active development, use this workflow:

```bash
#!/bin/bash
# deploy.sh - Development deployment script

set -e  # Exit on error

PROJECT_ID="your-project-id"
REGION="europe-west2"
SERVICE_NAME="requestry-scraper"

echo "🔨 Building container..."
gcloud builds submit --tag gcr.io/$PROJECT_ID/requestry

echo "🚀 Deploying to Cloud Run..."
gcloud run deploy $SERVICE_NAME \
    --image gcr.io/$PROJECT_ID/requestry \
    --region $REGION \
    --quiet  # Skip confirmation prompts

# Get the new service URL
SERVICE_URL=$(gcloud run services describe $SERVICE_NAME \
    --region=$REGION \
    --format="value(status.url)")

echo "✅ Deployment complete!"
echo "🌐 Service URL: $SERVICE_URL"
echo "🔍 View logs: gcloud logs read 'resource.type=cloud_run_revision AND resource.labels.service_name=$SERVICE_NAME' --limit=50"

# Test the deployment
echo "🧪 Testing deployment..."
if curl -s "$SERVICE_URL/health" | grep -q "healthy"; then
    echo "✅ Health check passed"
else
    echo "❌ Health check failed"
    exit 1
fi
```

### Rollback Strategy

If a deployment fails, rollback to a previous revision:

```bash
# List recent revisions
gcloud run revisions list \
    --service requestry-scraper \
    --region $REGION

# Rollback to a specific revision
REVISION_NAME="requestry-scraper-00001-abc"  # Use actual revision name
gcloud run services update-traffic requestry-scraper \
    --to-revisions $REVISION_NAME=100 \
    --region $REGION

echo "✅ Rolled back to revision: $REVISION_NAME"
```

### 6. Create Cloud Scheduler Jobs

```bash
# Create morning scheduler job (9:00 AM UK time)
gcloud scheduler jobs create http requestry-morning \
    --schedule="0 9 * * *" \
    --uri="$SERVICE_URL" \
    --http-method=POST \
    --time-zone="Europe/London" \
    --description="Daily morning scrape at 9am" \
    --location=europe-west2

# Create afternoon scheduler job (4:00 PM UK time)
gcloud scheduler jobs create http requestry-afternoon \
    --schedule="0 16 * * *" \
    --uri="$SERVICE_URL" \
    --http-method=POST \
    --time-zone="Europe/London" \
    --description="Daily afternoon scrape at 4pm" \
    --location=europe-west2

# Verify scheduler jobs
gcloud scheduler jobs list --location=europe-west2

# Test a job manually
gcloud scheduler jobs run requestry-morning --location=europe-west2
```

## Configuration Options

### Command Line Arguments

The application supports comprehensive command-line configuration:

#### Required Arguments (for CLI usage):
```bash
--url https://requestryadmin.barnsley.gov.uk/     # Requestry admin URL
--username your_username                           # Login username  
--password your_password                           # Login password
--credentials-file /path/to/credentials.json       # Google service account JSON
```

#### Optional Arguments:
```bash
# Google Cloud Configuration
--drive-folder-id FOLDER_ID                       # Google Drive folder for exports
--user-impersonate user@domain.com                # User to impersonate
--sheets-title "Custom_Title"                     # Google Sheets title
--cloud-project PROJECT_ID                        # Google Cloud project ID

# Processing Options
--workers 5                                       # Number of concurrent workers (default: 5)
--event-id 12345                                  # Process specific event only
--log-level DEBUG                                 # Logging level (DEBUG, INFO, WARNING, ERROR)

# Export Modes
--google-sheets                                   # Export to Google Sheets (auto-enabled in Cloud Run)
--dry-run                                         # Preview data without creating files

# Data Tracking
--disable-diff-tracking                           # Disable change detection
--disable-field-level-tracking                   # Track only record-level changes

# Caching (for local development)
--enable-cache                                    # Enable parquet file caching
--cache-file custom_cache.parquet                 # Custom cache file path
--clear-cache                                     # Clear cache before running
```

### Web Interface Configuration

The web interface provides form fields for all these options:

- **Authentication Settings**: URL, username, password (required)
- **Google Cloud Settings**: Drive folder, user impersonation, sheets title
- **Scraper Options**: Workers, log level, event ID, dry run mode
- **Data Tracking Options**: Diff tracking settings

### API Configuration

The API endpoints accept configuration via:

1. **Form Data** (POST body): `curl -X POST -d "workers=3&dry_run=on"`
2. **Query Parameters**: `curl -X POST "?workers=3&dry_run=true"`  
3. **Environment Variables**: Fallback defaults for missing parameters

### Cloud Run vs Local Development

| Feature | Local Development | Cloud Run |
|---------|-------------------|-----------|
| Configuration | CLI arguments or env vars | Web form + env vars |
| Authentication | JSON credentials file | Service account + impersonation |
| Export Options | Excel or Google Sheets | Google Sheets only |
| Access Method | Command line | Web browser + API |

### Cloud-Optimized Features

The application is optimized for cloud deployment with:
- **Web Interface**: User-friendly HTML form for manual operations
- **API Endpoints**: RESTful interface for programmatic access
- **Automatic Cloud Detection**: Optimizes behavior based on environment
- **Google Sheets Integration**: Seamless export to Google Sheets in cloud
- **Secure Authentication**: Service account-based authentication
- **Structured Logging**: Cloud-compatible logging with proper severity levels

## Service Account Impersonation Setup

### Why Use Impersonation?

Service account impersonation allows the Cloud Run service to create Google Sheets and Drive files that appear to be created by a specific user, rather than the service account. This provides:

- **Better organization**: Files appear under a user's account
- **Proper ownership**: Files are owned by the impersonated user
- **Team access**: Files automatically inherit the user's sharing permissions
- **Audit trail**: Actions appear as the user in logs

### Step-by-Step Impersonation Setup

#### 1. Enable APIs

```bash
# Enable required APIs
gcloud services enable \
    sheets.googleapis.com \
    drive.googleapis.com \
    iamcredentials.googleapis.com
```

#### 2. Grant Impersonation Permission

User impersonation is handled through **domain-wide delegation** configured in the Google Workspace Admin Console (Step 2b above). No additional project-level IAM roles are required.

```bash
# Verify domain-wide delegation is enabled (from Console setup)
gcloud iam service-accounts describe $SERVICE_ACCOUNT_EMAIL \
    --format="table(displayName,domainWideDelegationEnabled)"

# domainWideDelegationEnabled should show: true
```

#### 3. Test Impersonation Setup

**Important:** There are two types of "impersonation" to understand:

1. **Service Account Impersonation** (Google Cloud IAM): Your user account impersonating the service account
2. **User Impersonation** (Domain-wide delegation): The service account acting as a Google Workspace user

You can test impersonation from the CLI using several methods:

##### Method 1: Test with Requestry (Recommended)
```bash
# Set environment variables
export GOOGLE_USER_IMPERSONATE=user@yourdomain.com
export GOOGLE_CLOUD_PROJECT=requestry-scraper

# Test authentication without running the full scraper
uv run python -c "
from src.requestry.google_sheets_exporter import validate_google_sheets_config
try:
    validate_google_sheets_config()
    print('✅ Impersonation working!')
except Exception as e:
    print(f'❌ Impersonation failed: {e}')
"

# Test full scraper in dry-run mode (Google Sheets is built-in)
uv run requestry --dry-run --log-level DEBUG
```

##### Method 2: Test with gcloud (Quick Check)
```bash
# First, grant yourself permission to impersonate the service account (if not done already)
gcloud iam service-accounts add-iam-policy-binding $SERVICE_ACCOUNT_EMAIL \
    --member="user:$(gcloud auth list --filter=status:ACTIVE --format='value(account)')" \
    --role="roles/iam.serviceAccountTokenCreator"

# Test basic service account impersonation
gcloud auth print-access-token --impersonate-service-account=$SERVICE_ACCOUNT_EMAIL

# Test with specific scopes for Google Sheets/Drive
gcloud auth print-access-token \
    --impersonate-service-account=$SERVICE_ACCOUNT_EMAIL \
    --scopes=https://www.googleapis.com/auth/spreadsheets,https://www.googleapis.com/auth/drive

# If successful, you'll get an access token
# If it fails with PERMISSION_DENIED, run the add-iam-policy-binding command above
```

##### Method 3: Test with Google APIs Client
```bash
# Test creating a simple spreadsheet (requires credentials file for local testing)
uv run python -c "
import os
os.environ['GOOGLE_USER_IMPERSONATE'] = 'user@yourdomain.com'

from src.requestry.google_sheets_service import GoogleSheetsService

try:
    service = GoogleSheetsService()
    print('✅ Service initialized successfully')
    print(f'📧 Service account: {service.get_service_account_email()}')
    print(f'🔑 Impersonating: {os.environ.get(\"GOOGLE_USER_IMPERSONATE\", \"None\")}')
except Exception as e:
    print(f'❌ Service initialization failed: {e}')
"
```

##### Method 4: Test Specific API Access
```bash
# Test if the service account can access Google Sheets API
curl -H "Authorization: Bearer $(gcloud auth print-access-token --impersonate-service-account=$SERVICE_ACCOUNT_EMAIL)" \
     "https://sheets.googleapis.com/v4/spreadsheets?fields=files(id,name)" \
     --silent | python -m json.tool

# Test if the service account can access Google Drive API  
curl -H "Authorization: Bearer $(gcloud auth print-access-token --impersonate-service-account=$SERVICE_ACCOUNT_EMAIL)" \
     "https://www.googleapis.com/drive/v3/files?fields=files(id,name)" \
     --silent | python -m json.tool
```

##### Interpreting Test Results

**✅ Success Indicators:**
- Requestry validation: `"Google Sheets configuration validated successfully"`
- gcloud token: Returns a long JWT token string
- API calls: Return JSON data instead of error messages
- Service initialization: Shows service account email and impersonation target

**❌ Failure Indicators:**
- `"Permission denied"` → Domain-wide delegation not set up correctly
- `"Invalid credentials"` → Service account or credentials file issue  
- `"User does not have permission to impersonate"` → Missing delegation setup
- `"API not enabled"` → Enable Google Sheets/Drive APIs in Cloud Console

**🔧 Quick Diagnostics:**
```bash
# Quick health check script
echo "=== Service Account Health Check ==="
echo "Service Account: $SERVICE_ACCOUNT_EMAIL"
echo "Domain-wide delegation: $(gcloud iam service-accounts describe $SERVICE_ACCOUNT_EMAIL --format='value(domainWideDelegationEnabled)')"
echo "OAuth2 Client ID: $(gcloud iam service-accounts describe $SERVICE_ACCOUNT_EMAIL --format='value(oauth2ClientId)')"
echo ""
echo "Testing impersonation..."
if gcloud auth print-access-token --impersonate-service-account=$SERVICE_ACCOUNT_EMAIL > /dev/null 2>&1; then
    echo "✅ Basic impersonation: WORKING"
else
    echo "❌ Basic impersonation: FAILED"
fi
```

### Common Impersonation Issues

#### Issue 1: "Permission denied" errors

**Symptoms:**
```
ERROR: Failed to authenticate with Google Sheets: User does not have permission to impersonate service account
ERROR: (gcloud.auth.print-access-token) User does not have permission to access service account
```

**Solutions:**
1. Verify domain-wide delegation is enabled in Google Cloud Console
2. Check Google Workspace Admin Console delegation setup
3. Ensure OAuth2 Client ID is correct
4. Verify scopes include both Sheets and Drive

**Test Commands:**
```bash
# Check domain-wide delegation status
gcloud iam service-accounts describe $SERVICE_ACCOUNT_EMAIL \
    --format="table(displayName,domainWideDelegationEnabled)"

# Verify OAuth2 Client ID
gcloud iam service-accounts describe $SERVICE_ACCOUNT_EMAIL \
    --format="value(oauth2ClientId)"

# Test basic impersonation (should NOT fail with permission denied)
gcloud auth print-access-token \
    --impersonate-service-account=$SERVICE_ACCOUNT_EMAIL
```

#### Issue 2: "Access denied" for shared drives

**Symptoms:**
```
ERROR: Insufficient permissions to access shared drive
```

**Solutions:**
1. Add the impersonated user to the shared drive
2. Grant appropriate permissions (Editor or higher)
3. Use the correct shared drive folder ID

#### Issue 3: Files created under service account instead of user

**Symptoms:**
- Files appear under service account email
- `GOOGLE_USER_IMPERSONATE` not working

**Solutions:**
1. Verify environment variable is set:
   ```bash
   echo $GOOGLE_USER_IMPERSONATE
   ```

2. Check Cloud Run environment variables:
   ```bash
   gcloud run services describe requestry-scraper \
       --region=europe-west2 \
       --format="export"
   ```

3. Verify domain-wide delegation scopes

### Testing Impersonation

#### Local Testing

```bash
# Test with impersonation
export GOOGLE_USER_IMPERSONATE=user@yourdomain.com
uv run requestry --dry-run

# Test without impersonation (comment out or unset)
# unset GOOGLE_USER_IMPERSONATE
# uv run requestry --dry-run
```

#### Cloud Run Testing

```bash
# Check logs for impersonation messages
gcloud logs read "resource.type=cloud_run_revision AND resource.labels.service_name=requestry-scraper" \
    --filter="textPayload:impersonat" \
    --limit=10

# Trigger manual test
curl -X POST $SERVICE_URL
```

## Security Best Practices

### 1. Secure Authentication (Already Implemented) ✅

The deployment uses the **secure authentication model**:

- ✅ **No credentials in container**: Service account authentication is automatic
- ✅ **No JSON keys**: Cloud Run uses the attached service account
- ✅ **Environment detection**: Automatically switches between local/cloud auth
- ✅ **User impersonation**: Files created under specified user account

```bash
# Verify secure deployment
gcloud run services describe requestry-scraper \
    --region=europe-west2 \
    --format="value(spec.template.spec.serviceAccountName)"
# Should show: $SERVICE_ACCOUNT_EMAIL
```

### 2. Use Secret Manager

Store sensitive data in Secret Manager:

```bash
# Store credentials in Secret Manager
gcloud secrets create requestry-credentials \
    --data-file=credentials.json

# Store passwords
echo -n "your_password" | gcloud secrets create requestry-password \
    --data-file=-
```

### 3. Restrict Service Account Permissions

The service account permissions are managed through:

1. **Domain-wide delegation**: Controls OAuth scope access (configured in Google Workspace Admin Console)
2. **Drive folder sharing**: Controls access to specific folders/files
3. **Google Cloud IAM**: Only needs basic API access permissions

```bash
# The service account only needs these minimal project permissions:
# - Domain-wide delegation (for user impersonation)
# - API access (automatically granted to service accounts)
# 
# File/folder permissions are handled through Drive sharing, not IAM roles

echo "Permissions are managed through domain-wide delegation and Drive folder sharing"
```

## Monitoring and Logging

### 1. Enable Logging

```bash
# View logs
gcloud logs read "resource.type=cloud_run_revision AND resource.labels.service_name=requestry-scraper"

# Set up log-based alerts
gcloud logging metrics create requestry_errors \
    --description="Requestry scraper errors" \
    --log-filter="resource.type=cloud_run_revision AND severity>=ERROR"
```

### 2. Set Up Monitoring

```bash
# Create uptime check
gcloud monitoring uptime-check-configs create \
    --hostname=requestry-scraper-YOUR_HASH-uc.a.run.app \
    --display-name="Requestry Scraper Health Check"
```

## Troubleshooting

### Common Issues

1. **Authentication Errors**
   - Verify service account has correct permissions
   - Check that credentials file is properly mounted
   - Ensure Google Sheets API is enabled

2. **Permission Errors**
   - Share Google Drive folder with service account
   - Grant Editor permissions to the service account
   - Check IAM roles in GCP Console

3. **Timeout Errors**
   - Increase timeout settings in Cloud Run/Functions
   - Reduce number of workers
   - Process fewer events per execution

4. **Memory Errors**
   - Increase memory allocation
   - Reduce concurrent workers
   - Process events in batches

### Debug Commands

```bash
# Test locally with cloud configuration
export GOOGLE_CLOUD_PROJECT=requestry-scraper
python -m requestry.app --dry-run --log-level DEBUG

# Check service account permissions
gcloud iam service-accounts get-iam-policy $SERVICE_ACCOUNT_EMAIL

# View recent logs
gcloud logs read "resource.type=cloud_run_revision" --limit=50
```

## Cost Optimization

### 1. Resource Sizing

- **Memory**: Start with 1GB, adjust based on usage
- **CPU**: 1 vCPU is usually sufficient
- **Timeout**: Set appropriate timeout (max 15 minutes for Cloud Run)

### 2. Scheduling

- Run during off-peak hours
- Use appropriate frequency (daily vs hourly)
- Consider time zones for your data

### 3. Monitoring Costs

```bash
# Set up billing alerts
gcloud billing budgets create \
    --billing-account=YOUR_BILLING_ACCOUNT \
    --display-name="Requestry Scraper Budget" \
    --budget-amount=10
```

## Example Cron Expressions

```bash
# Daily at 9 AM
0 9 * * *

# Every weekday at 8 AM
0 8 * * 1-5

# Every hour during business hours
0 9-17 * * 1-5

# Weekly on Sunday at midnight
0 0 * * 0
```

## Quick Setup Summary

### Complete Deployment Script 🚀

Here's the complete setup in one script:

```bash
#!/bin/bash
# complete-setup.sh - Full Requestry deployment script

set -e  # Exit on error

# Configuration - UPDATE THESE VALUES
PROJECT_ID="your-project-id"
SERVICE_NAME="requestry-scraper"
REGION="europe-west2"
USER_EMAIL="user@yourdomain.com"  # User to impersonate
FOLDER_ID="your-drive-folder-id"
REQUESTRY_USERNAME="your_username"
REQUESTRY_PASSWORD="your_password"

echo "🚀 Starting Requestry deployment..."
echo "Project: $PROJECT_ID"
echo "Region: $REGION" 
echo "User impersonation: $USER_EMAIL"

# 1. Enable required APIs
echo "📡 Enabling required APIs..."
gcloud services enable \
    run.googleapis.com \
    cloudbuild.googleapis.com \
    cloudscheduler.googleapis.com \
    sheets.googleapis.com \
    drive.googleapis.com \
    secretmanager.googleapis.com

# 2. Create service account
echo "👤 Creating service account..."
gcloud iam service-accounts create requestry-scraper \
    --display-name="Requestry Scraper Service Account" \
    --description="Service account for Requestry scraper with Google Sheets access"

SERVICE_ACCOUNT_EMAIL=$(gcloud iam service-accounts list \
    --filter="displayName:Requestry Scraper Service Account" \
    --format="value(email)")

# 3. Grant impersonation permission for testing
echo "🔐 Setting up impersonation permissions..."
gcloud iam service-accounts add-iam-policy-binding $SERVICE_ACCOUNT_EMAIL \
    --member="user:$(gcloud auth list --filter=status:ACTIVE --format='value(account)')" \
    --role="roles/iam.serviceAccountTokenCreator"

# 4. Create secrets in Secret Manager
echo "🔒 Creating secrets..."
echo -n "$REQUESTRY_USERNAME" | gcloud secrets create requestry-username --data-file=-
echo -n "$REQUESTRY_PASSWORD" | gcloud secrets create requestry-password --data-file=-

# Grant service account access to secrets
gcloud secrets add-iam-policy-binding requestry-username \
    --member="serviceAccount:$SERVICE_ACCOUNT_EMAIL" \
    --role="roles/secretmanager.secretAccessor"

gcloud secrets add-iam-policy-binding requestry-password \
    --member="serviceAccount:$SERVICE_ACCOUNT_EMAIL" \
    --role="roles/secretmanager.secretAccessor"

# 5. Get OAuth2 Client ID for domain-wide delegation
OAUTH2_CLIENT_ID=$(gcloud iam service-accounts describe $SERVICE_ACCOUNT_EMAIL \
    --format="value(oauth2ClientId)")

echo ""
echo "🔑 MANUAL STEPS REQUIRED:"
echo "========================================="
echo "1. Go to Google Cloud Console > IAM & Admin > Service Accounts"
echo "2. Click on: $SERVICE_ACCOUNT_EMAIL"
echo "3. Go to Details tab > Advanced settings"
echo "4. Check 'Enable Google Workspace Domain-wide Delegation'"
echo "5. Save changes"
echo ""
echo "6. Go to Google Workspace Admin Console > Security > API controls > Domain-wide delegation"
echo "7. Add Client ID: $OAUTH2_CLIENT_ID"
echo "8. Add Scopes: https://www.googleapis.com/auth/spreadsheets,https://www.googleapis.com/auth/drive"
echo "9. Click Authorize"
echo ""
echo "❗ Also ensure you have the service account JSON credentials file ready"
echo "   and create a secret: gcloud secrets create requestry-credentials --data-file=./credentials.json"
echo ""
echo "Press Enter after completing these steps..."
read

# 6. Build and deploy
echo "🔨 Building container..."
gcloud builds submit --tag gcr.io/$PROJECT_ID/requestry

echo "🚀 Deploying to Cloud Run..."
gcloud run deploy $SERVICE_NAME \
    --image gcr.io/$PROJECT_ID/requestry \
    --service-account $SERVICE_ACCOUNT_EMAIL \
    --region $REGION \
    --timeout 900 \
    --memory 1Gi \
    --cpu 1 \
    --allow-unauthenticated \
    --set-secrets="REQUESTRY_USERNAME=requestry-username:latest,REQUESTRY_PASSWORD=requestry-password:latest" \
    --set-env-vars="REQUESTRY_URL=https://requestryadmin.barnsley.gov.uk/,GOOGLE_DRIVE_FOLDER_ID=$FOLDER_ID,GOOGLE_SHEETS_TITLE=Requestry_Data,GOOGLE_USER_IMPERSONATE=$USER_EMAIL,GOOGLE_CLOUD_PROJECT=$PROJECT_ID,GOOGLE_APPLICATION_CREDENTIALS=/etc/secrets/credentials.json"

# 7. Get service URL
SERVICE_URL=$(gcloud run services describe $SERVICE_NAME \
    --region=$REGION --format="value(status.url)")

# 8. Create scheduler jobs
echo "⏰ Creating scheduler jobs..."
gcloud scheduler jobs create http requestry-morning \
    --schedule="0 9 * * *" \
    --uri="$SERVICE_URL" \
    --http-method=POST \
    --time-zone="Europe/London" \
    --description="Daily morning scrape at 9am" \
    --location=$REGION

gcloud scheduler jobs create http requestry-afternoon \
    --schedule="0 16 * * *" \
    --uri="$SERVICE_URL" \
    --http-method=POST \
    --time-zone="Europe/London" \
    --description="Daily afternoon scrape at 4pm" \
    --location=$REGION

echo ""
echo "✅ Deployment complete!"
echo "========================================="
echo "🌐 Web Interface: $SERVICE_URL"
echo "🔗 API Endpoint: $SERVICE_URL (POST)"
echo "❤️ Health Check: $SERVICE_URL/health"
echo "📊 Files will be created as: $USER_EMAIL"
echo "👤 Service Account: $SERVICE_ACCOUNT_EMAIL"
echo ""
echo "🧪 Test the deployment:"
echo "curl $SERVICE_URL/health"
echo ""
echo "📖 View logs:"
echo "gcloud logs read 'resource.type=cloud_run_revision AND resource.labels.service_name=$SERVICE_NAME' --limit=20"
```

### Minimal Redeployment Script

For updates after the initial setup:

```bash
#!/bin/bash
# redeploy.sh - Quick redeployment script

PROJECT_ID="your-project-id"
REGION="europe-west2"
SERVICE_NAME="requestry-scraper"

echo "🔄 Redeploying $SERVICE_NAME..."

# Build and deploy
gcloud builds submit --tag gcr.io/$PROJECT_ID/requestry && \
gcloud run deploy $SERVICE_NAME \
    --image gcr.io/$PROJECT_ID/requestry \
    --region $REGION \
    --quiet

# Get service URL
SERVICE_URL=$(gcloud run services describe $SERVICE_NAME \
    --region=$REGION --format="value(status.url)")

echo "✅ Redeployment complete!"
echo "🌐 Service URL: $SERVICE_URL"

# Test deployment
if curl -s "$SERVICE_URL/health" | grep -q "healthy"; then
    echo "✅ Health check passed"
else
    echo "❌ Health check failed"
    exit 1
fi
```

## Authentication Model Reference

### Local Development
```mermaid
graph LR
    A[Local Code] --> B[cloud_auth.py]
    B --> C{Environment?}
    C -->|Local| D[requestry-credentials.json]
    C -->|Cloud Vars Set| E[Default Credentials]
    D --> F[Google Sheets API]
    E --> F
```

### Cloud Run Deployment
```mermaid
graph LR
    A[Cloud Run] --> B[Automatic Service Account]
    B --> C[Domain-Wide Delegation]
    C --> D[User Impersonation]
    D --> E[Google Sheets API]
    E --> F[Files Created as User]
```

## Support

For issues with Google Cloud deployment:

1. **Authentication Issues**: Check service account and domain-wide delegation
2. **Impersonation Issues**: Verify Google Workspace Admin Console setup
3. **Permission Issues**: Check Drive folder sharing and service account roles
4. **Deployment Issues**: Review logs using `gcloud logs read`
5. **Scheduler Issues**: Verify Cloud Scheduler job configuration

### Key Log Commands

```bash
# Check authentication logs
gcloud logs read "resource.type=cloud_run_revision" \
    --filter="textPayload:authenticat OR textPayload:impersonat" \
    --limit=20

# Check error logs
gcloud logs read "resource.type=cloud_run_revision AND severity>=ERROR" \
    --limit=10

# Check scheduler execution
gcloud logs read "resource.type=cloud_scheduler_job" \
    --limit=10
```

The scraper includes **automatic environment detection** and comprehensive error handling to help diagnose issues in cloud environments.