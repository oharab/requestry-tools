# Google Cloud Deployment Guide

This guide explains how to deploy the Requestry scraper to Google Cloud Platform (GCP) as a cron job that exports data to Google Sheets.

## Overview

The Requestry scraper can be deployed to Google Cloud in several ways:
- **Cloud Run** (Recommended for scheduled jobs)
- **Cloud Functions** (For event-driven execution)
- **Compute Engine** (For more control over the environment)

## Prerequisites

1. **Google Cloud Project**: Create a GCP project with billing enabled
2. **APIs Enabled**: Enable the following APIs:
   - Google Sheets API
   - Google Drive API
   - Cloud Run API (if using Cloud Run)
   - Cloud Functions API (if using Cloud Functions)

## Setup Steps

### 1. Create Service Account

```bash
# Create a service account for the scraper
gcloud iam service-accounts create requestry-scraper \
    --display-name="Requestry Scraper Service Account"

# Get the service account email
SERVICE_ACCOUNT_EMAIL=$(gcloud iam service-accounts list \
    --filter="displayName:Requestry Scraper Service Account" \
    --format="value(email)")

# Grant necessary permissions
gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
    --member="serviceAccount:$SERVICE_ACCOUNT_EMAIL" \
    --role="roles/sheets.editor"

# Create and download credentials
gcloud iam service-accounts keys create credentials.json \
    --iam-account=$SERVICE_ACCOUNT_EMAIL
```

### 2. Create Google Drive Folder

1. Create a folder in Google Drive for your exports
2. Share the folder with the service account email (with Editor permissions)
3. Copy the folder ID from the URL: `https://drive.google.com/drive/folders/FOLDER_ID`

### 3. Environment Variables

Create a `.env` file or set environment variables:

```bash
# Required for scraping
REQUESTRY_USERNAME=your_username
REQUESTRY_PASSWORD=your_password

# Required for Google Sheets
GOOGLE_SHEETS_CREDENTIALS_PATH=/path/to/credentials.json
GOOGLE_DRIVE_FOLDER_ID=your_folder_id
GOOGLE_SHEETS_TITLE=Requestry_Data

# Optional
GOOGLE_CLOUD_PROJECT=your_project_id
```

## Deployment Options

### Option 1: Cloud Run (Recommended)

Cloud Run is ideal for scheduled jobs with the Cloud Scheduler.

#### 1. Create Dockerfile

```dockerfile
FROM python:3.13-slim

WORKDIR /app

# Install dependencies
COPY pyproject.toml ./
RUN pip install --no-cache-dir -e .

# Copy application code
COPY src/ ./src/

# Copy credentials (if not using workload identity)
COPY credentials.json ./

# Set environment variables
ENV GOOGLE_SHEETS_CREDENTIALS_PATH=/app/credentials.json
ENV PYTHONUNBUFFERED=1

# Command to run the scraper
CMD ["python", "-m", "requestry.app", "--google-sheets", "--workers", "3"]
```

#### 2. Build and Deploy

```bash
# Build the container
gcloud builds submit --tag gcr.io/YOUR_PROJECT_ID/requestry-scraper

# Deploy to Cloud Run
gcloud run deploy requestry-scraper \
    --image gcr.io/YOUR_PROJECT_ID/requestry-scraper \
    --platform managed \
    --region us-central1 \
    --timeout 900 \
    --memory 1Gi \
    --cpu 1 \
    --no-allow-unauthenticated \
    --set-env-vars="REQUESTRY_USERNAME=$REQUESTRY_USERNAME,REQUESTRY_PASSWORD=$REQUESTRY_PASSWORD,GOOGLE_DRIVE_FOLDER_ID=$GOOGLE_DRIVE_FOLDER_ID"
```

#### 3. Create Cloud Scheduler Job

```bash
# Create a scheduler job to run daily at 9 AM
gcloud scheduler jobs create http requestry-daily \
    --schedule="0 9 * * *" \
    --uri="https://requestry-scraper-YOUR_HASH-uc.a.run.app" \
    --http-method=POST \
    --oidc-service-account-email=$SERVICE_ACCOUNT_EMAIL \
    --time-zone="America/New_York"
```

### Option 2: Cloud Functions

Cloud Functions are good for event-driven execution.

#### 1. Create main.py

```python
import functions_framework
from requestry.app import main as requestry_main

@functions_framework.http
def requestry_function(request):
    """HTTP Cloud Function to run the Requestry scraper."""
    try:
        # Override sys.argv to simulate command line arguments
        import sys
        original_argv = sys.argv
        sys.argv = ['requestry', '--google-sheets', '--workers', '2']
        
        # Run the scraper
        requestry_main()
        
        return {'status': 'success', 'message': 'Scraper completed successfully'}
    except Exception as e:
        return {'status': 'error', 'message': str(e)}, 500
    finally:
        sys.argv = original_argv
```

#### 2. Deploy Cloud Function

```bash
gcloud functions deploy requestry-scraper \
    --runtime python313 \
    --trigger-http \
    --entry-point requestry_function \
    --timeout 540 \
    --memory 1024MB \
    --set-env-vars="REQUESTRY_USERNAME=$REQUESTRY_USERNAME,REQUESTRY_PASSWORD=$REQUESTRY_PASSWORD,GOOGLE_SHEETS_CREDENTIALS_PATH=credentials.json,GOOGLE_DRIVE_FOLDER_ID=$GOOGLE_DRIVE_FOLDER_ID"
```

## Configuration Options

### Command Line Arguments

When deploying, you can customize the scraper behavior:

```bash
# Basic Google Sheets export
--google-sheets

# Custom number of workers
--workers 3

# Target specific event
--event-id 12345

# Custom sheets title
--sheets-title "My_Custom_Data"

# Debug mode
--log-level DEBUG
```

### Auto-Detection

The scraper automatically detects Google Cloud environment and:
- Enables Google Sheets mode by default
- Configures appropriate logging for cron jobs
- Sets up cloud-specific error handling

## Security Best Practices

### 1. Use Workload Identity (Recommended)

Instead of storing credentials in the container:

```bash
# Enable Workload Identity
gcloud container clusters update YOUR_CLUSTER \
    --workload-pool=YOUR_PROJECT_ID.svc.id.goog

# Bind the service account
gcloud iam service-accounts add-iam-policy-binding \
    --role roles/iam.workloadIdentityUser \
    --member "serviceAccount:YOUR_PROJECT_ID.svc.id.goog[default/requestry-scraper]" \
    $SERVICE_ACCOUNT_EMAIL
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

Grant only necessary permissions:

```bash
# Minimal permissions for Google Sheets
gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
    --member="serviceAccount:$SERVICE_ACCOUNT_EMAIL" \
    --role="roles/sheets.editor"

# If using Drive API
gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
    --member="serviceAccount:$SERVICE_ACCOUNT_EMAIL" \
    --role="roles/drive.file"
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
export GOOGLE_CLOUD_PROJECT=your_project_id
python -m requestry.app --google-sheets --dry-run --log-level DEBUG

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

## Support

For issues with Google Cloud deployment:

1. Check the logs using `gcloud logs read`
2. Review the error handling output
3. Verify all APIs are enabled
4. Check service account permissions
5. Ensure the Google Drive folder is shared correctly

The scraper includes comprehensive error handling and logging to help diagnose issues in cloud environments.