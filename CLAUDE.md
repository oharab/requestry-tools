# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Requestry is a **cloud-first Python application** for extracting and parsing event booking data from HTML pages and exporting to Google Sheets. It runs exclusively in Google Cloud Run environments and provides robust data extraction capabilities for event management systems, focusing on scraping event information, bookings, and attendee details with Google Sheets integration.

## Core Architecture

### Data Models (models.py)
- **Event**: Represents events with id, name, date/time, venue, and associated bookings
- **Booking**: Represents individual bookings with customer info, payment status, and children
- **Child**: Represents attendee details with personal info and medical requirements
- All models use dataclasses for type safety and immutability

### Parser System (parser.py)
The parser module contains the core HTML parsing logic:
- `parse_events()`: Extracts events from listing pages with generator pattern
- `parse_event_details()`: Enriches events with venue and timing details
- `parse_bookings()`: Parses bookings by status (Confirmed, Pending, Cancelled, Waiting List)
- `parse_booking_details()`: Extracts detailed booking and child information
- Uses BeautifulSoup for HTML parsing with specific CSS selectors and table structures
- Comprehensive debug logging throughout all parsing functions
- Refactored into smaller, focused helper functions for maintainability

### Service Layer (services.py, scraper.py)
- **ScraperService**: Handles HTTP requests and session management with retry logic
- **AsyncScraperService**: Async version with semaphore-based concurrency control
- **run_scraper()**: Orchestrates the complete scraping workflow (synchronous)
- **run_scraper_async()**: Async version with concurrent event and booking processing
- Implements pagination handling for large event lists
- Exponential backoff retry logic using tenacity for robust error handling
- CSRF token extraction and validation for secure authentication

### Diff Tracking System (diff_tracker.py)
The diff tracking module implements Change Data Capture (CDC) functionality:
- **DataDiffTracker**: Main class for comparing data extracts and detecting changes
- **RecordKey**: Composite key for uniquely identifying records (event_id, booking_id, child_name)
- **ChangeRecord**: Represents detected changes with field-level details
- **ChangeType**: Enum for INSERT, UPDATE, DELETE operations
- **Direct Google Sheets comparison**: Compares Google Sheets data directly without file conversion
- **Comprehensive phone normalization**: Handles UK, international (+44, 44), and various formats
- **Value normalization**: Treats "None", "NA", "N/A" strings as equivalent to null values
- **Historical preservation**: Maintains historical Changes sheet data between runs
- Tracks field-level changes for detailed audit trails
- Exports changes to a dedicated "Changes" sheet in Google Sheets outputs
- Configurable field-level tracking and comprehensive error handling
- **100% accuracy**: Eliminates false positive changes through improved comparison logic

## Common Development Commands

```bash
# Install dependencies
uv sync

# Run tests
uv run pytest

# Run tests with coverage
uv run pytest --cov=src/requestry --cov-report=term-missing

# Run specific test file
uv run pytest tests/test_parser.py -v

# Show all available command-line options
uv run requestry --help

# Basic scraper run (all core arguments required)
uv run requestry \
    --url https://requestryadmin.barnsley.gov.uk/ \
    --username your_username \
    --password your_password \
    --credentials-file /path/to/service-account.json \
    --user-impersonate user@domain.com \
    --drive-folder-id your_folder_id

 \

# Run scraper for specific event ID (useful for testing)
uv run requestry \
    --url https://requestryadmin.barnsley.gov.uk/ \
    --username your_username \
    --password your_password \
    --credentials-file /path/to/service-account.json \
    --user-impersonate user@domain.com \
    --drive-folder-id your_folder_id \
    --event-id 48139 \
    --log-level DEBUG

# Run with custom number of concurrent workers
uv run requestry \
    --url https://requestryadmin.barnsley.gov.uk/ \
    --username your_username \
    --password your_password \
    --credentials-file /path/to/service-account.json \
    --user-impersonate user@domain.com \
    --drive-folder-id your_folder_id \
    --workers 10

# Run synchronous scraper (single worker)
uv run requestry \
    --url https://requestryadmin.barnsley.gov.uk/ \
    --username your_username \
    --password your_password \
    --credentials-file /path/to/service-account.json \
    --user-impersonate user@domain.com \
    --drive-folder-id your_folder_id \
    --workers 1


# Diff tracking options
uv run requestry \
    --url https://requestryadmin.barnsley.gov.uk/ \
    --username your_username \
    --password your_password \
    --credentials-file /path/to/service-account.json \
    --user-impersonate user@domain.com \
    --drive-folder-id your_folder_id \
    --disable-diff-tracking  # Disable change detection
```

## Key Technical Details

### Date/Time Parsing
The parser handles complex date formats like "Monday, 28 July 2025\n09:30 to 13:30" and converts them to Python date/time objects using the **DateTimeParser** utility class:
- Consolidated date/time parsing logic to eliminate code duplication
- Comprehensive month name mapping and format handling
- Debug logging for all parsing operations
- Robust error handling for malformed date strings

### HTML Structure Dependencies
The parser relies on specific HTML structures:
- Events table: `table.ui.celled.table.striped.table-fixed.clickable`
- Booking tabs: `div.ui.tab[data-tab="Bookings|Pending-List|Cancelled-List|Wait-List"]`
- Attendee details: Tables following `h3` headers containing "Attendee details"

### Testing Strategy
- Comprehensive test suite with 89% coverage
- Uses pytest with fixtures for HTML content
- Tests rely on actual HTML files: `EventBooking_Index_48139.html`, `EventBooking_View_108568.html`, `Event.html`
- Tests cover all parser functions, error handling, and edge cases

### Export Functionality (Cloud-First)
- **Google Sheets export only** via `google_sheets_exporter.py` and `google_sheets_service.py`
- **Cloud Run exclusive**: Application only runs in Google Cloud Run environment
- Null-safe sheet naming with fallback to Event_ID format
- Comprehensive data validation to prevent export errors
- **Phone number formatting**: Preserves phone numbers as strings (prefixed with apostrophe) to prevent conversion to scientific notation
- **International phone support**: Automatically converts +44 and 44 prefixed numbers to UK format (07xxx)
- **Enhanced phone normalization**: Handles "Doctor details (name and phone number)" field formatting
- **String value consistency**: Ensures "None", "NA", "N/A" strings are treated consistently across exports
- **Version history**: Google Sheets updates preserve built-in version history instead of creating separate files
- **Historical Changes preservation**: Maintains complete audit trail across multiple runs

## Dependencies
- **beautifulsoup4 + lxml**: HTML parsing
- **google-cloud-logging**: Native Google Cloud Logging integration for cloud-first logging
- **httpx**: HTTP client for both sync and async web requests
- **pandas**: Data processing for Google Sheets export
- **gspread**: Google Sheets API client
- **google-api-python-client**: Google Drive API for shared drive support
- **google-auth**: OAuth2 authentication for Google services
- **tenacity**: Retry logic with exponential backoff
- **python-dotenv**: Environment variable management
- **pytest + pytest-cov**: Testing framework

## Performance Features

### Async Processing
- **Concurrent event processing**: Multiple events processed simultaneously
- **Concurrent booking processing**: All bookings within an event processed in parallel
- **Configurable workers**: Control concurrency with --workers parameter (default: 5)
- **Semaphore protection**: Prevents overwhelming the server with too many requests
- **Backward compatibility**: Automatically falls back to sync mode when workers=1

### Reliability Features
- **Retry logic**: Automatic retry with exponential backoff for network errors
- **Credential validation**: Pre-flight validation of required environment variables
- **Comprehensive error handling**: Graceful handling of parsing and network errors
- **Debug logging**: Detailed logging for troubleshooting extraction issues

## Configuration

### Configuration Methods

#### Command-Line Interface (Recommended)
The application uses explicit command-line arguments for all configuration:

```bash
# Required arguments
--url https://requestryadmin.barnsley.gov.uk/     # Requestry admin URL
--username your_username                           # Login username  
--password your_password                           # Login password
--credentials-file /path/to/service-account.json   # Google service account JSON file

# Optional arguments
--drive-folder-id your_folder_id                  # Google Drive folder ID
--user-impersonate user@domain.com                # User email for impersonation  
--cloud-project your-project-id                   # Google Cloud project ID
--sheets-title "Custom_Title"                     # Google Sheets document title
--workers 10                                      # Number of concurrent workers
--log-level DEBUG                                 # Logging level
--disable-diff-tracking                           # Disable change detection
```

#### Environment Variables (Web Service Only)
For Cloud Run web service deployment, configuration is provided via environment variables:

```bash
# Required for web service
REQUESTRY_URL=https://requestryadmin.barnsley.gov.uk/
REQUESTRY_USERNAME=your_username
REQUESTRY_PASSWORD=your_password

# Required for Google Sheets export (Cloud Run web service)
GOOGLE_APPLICATION_CREDENTIALS=/etc/secrets/credentials.json  # Path to mounted service account key file
GOOGLE_DRIVE_FOLDER_ID=your_drive_folder_id
GOOGLE_SHEETS_TITLE=Requestry_Data
GOOGLE_USER_IMPERSONATE=user@domain.com  # Required for proper file ownership and domain-wide delegation
GOOGLE_CLOUD_PROJECT=your-project-id

# Note: Use Google Secret Manager to securely mount service account JSON key
# Web service converts environment variables to command-line arguments internally
```

### Logging Configuration

The application uses cloud-first logging that automatically adapts to the deployment environment:

#### Cloud Run Logging (Production)
When running in Google Cloud Run, the application automatically uses Google Cloud Logging for native integration:

- **Native Cloud Logging**: Uses `google-cloud-logging` library for direct integration with Google Cloud Logging
- **Automatic Setup**: Cloud Logging client automatically configures handlers and formatters
- **No Duplicate Messages**: Clears existing handlers before setup to prevent message duplication
- **Structured Logging**: Logs are automatically structured and indexed by Google Cloud Logging
- **Proper Severity Mapping**: Python logging levels map directly to Cloud Logging severity levels
- **Rich Context**: Includes module name, function name, line numbers, and custom context
- **Resource Attribution**: Logs are automatically attributed to the correct Cloud Run service and revision
- **Request Context**: Web service logs include client IP, user agent, and request parameters

#### Local Development Logging
For local development, the application uses standard Python logging:

- **Human-Readable Format**: Timestamp + module + level + function:line + message format
- **File Logging**: Logs written to file with configurable rotation
- **Console Output**: Standard error output for immediate feedback
- **Fallback Support**: Graceful fallback if Cloud Logging setup fails

#### Environment Detection
The application automatically detects the Cloud Run environment using:
- `K_SERVICE` environment variable (Cloud Run service name)
- `CLOUD_RUN_SERVICE` environment variable (alternative detection)

#### Log Levels
- **Web Service**: Uses `INFO` level by default for production-appropriate verbosity
- **Scraper Application**: Configurable via `--log-level` parameter (DEBUG, INFO, WARNING, ERROR, CRITICAL)

#### Cloud Logging Integration
In Cloud Run, logs automatically appear in:
- **Google Cloud Console** → Logging → Logs Explorer
- **Native Integration**: Logs appear with proper Cloud Run resource attribution
- **Filter by severity**: Use the severity dropdown (INFO, WARNING, ERROR, CRITICAL)
- **Search by module**: Filter logs by specific modules (e.g., `requestry.cloud_auth`)
- **Structured queries**: Native Cloud Logging query language support
- **Request tracing**: Automatic correlation with Cloud Run request traces

### Command Line Options

#### Required Arguments
- `--url URL`: Requestry admin URL (e.g., https://requestryadmin.barnsley.gov.uk/)
- `--username USERNAME`: Requestry login username
- `--password PASSWORD`: Requestry login password  
- `--credentials-file PATH`: Path to Google service account JSON credentials file

#### Optional Arguments
- `--drive-folder-id ID`: Google Drive folder ID where sheets should be created
- `--user-impersonate EMAIL`: Email of Google Workspace user to impersonate for file ownership
- `--cloud-project ID`: Google Cloud project ID
- `--sheets-title TITLE`: Base title for Google Sheets document (default: Requestry_Data)

#### Application Behavior
- `--workers N`: Number of concurrent workers for async processing (default: 5)
- `--event-id ID`: Process only specific event ID instead of all events
- `--log-level LEVEL`: Set logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)

#### Diff Tracking Options
- `--disable-diff-tracking`: Disable change detection and diff tracking
- `--disable-field-level-tracking`: Only track record-level changes (not field-level)


## Google Cloud Emulator Support for Offline Development

Although Requestry is designed as a cloud-first application, it includes comprehensive Google Cloud emulator support for offline development and debugging. This enables developers to test and debug the application without requiring internet connectivity or actual Google Cloud credentials.

### Emulator Features

#### Supported Services
- **Google Cloud Logging**: Local file-based logging with rotation
- **Google Sheets API**: Mock spreadsheet service with local JSON storage
- **Google Drive API**: Mock drive service for folder and file operations
- **Authentication**: Mock credentials that bypass real Google authentication

#### Automatic Detection
The application automatically detects emulator mode through several methods:
- Environment variable `USE_CLOUD_EMULATORS=true`
- Environment variable `REQUESTRY_EMULATOR_MODE=true`
- Presence of Google Cloud emulator environment variables (e.g., `DATASTORE_EMULATOR_HOST`)

### Quick Setup

#### Method 1: Using the Convenience Script (Recommended)
```bash
# Start emulators and run Requestry in one command
./scripts/run_with_emulators.sh --url https://example.com --username test --password test --log-level DEBUG
```

#### Method 2: Manual Setup
```bash
# 1. Set up emulator environment
source .env.emulator

# 2. Start emulators
python scripts/start_emulators.py --monitor

# 3. In another terminal, run Requestry
uv run requestry --url https://example.com --username test --password test --log-level DEBUG
```

#### Method 3: Environment Variables Only
```bash
# Set emulator mode
export USE_CLOUD_EMULATORS=true
export GOOGLE_CLOUD_PROJECT=emulator-project

# Run Requestry - it will automatically use mock services
uv run requestry --url https://example.com --username test --password test
```

### Detailed Setup Instructions

#### Prerequisites
- **Google Cloud SDK** installed and configured
- **Python 3.9+** with the project dependencies
- **Internet connection** (only for initial gcloud setup)

#### Step 1: Install Google Cloud SDK
```bash
# Install gcloud CLI if not already installed
# https://cloud.google.com/sdk/docs/install

# Verify installation
gcloud --version
```

#### Step 2: Configure Emulator Environment
```bash
# Copy the emulator environment template
cp .env.emulator .env.emulator.local

# Edit with your test configuration (optional)
nano .env.emulator.local

# Load the environment
source .env.emulator.local
```

#### Step 3: Start Emulators
```bash
# Start all supported emulators
python scripts/start_emulators.py

# Or start specific emulators only
python scripts/start_emulators.py --datastore-only
python scripts/start_emulators.py --firestore-only
python scripts/start_emulators.py --pubsub-only

# Monitor emulators (keeps them running)
python scripts/start_emulators.py --monitor

# Stop all emulators
python scripts/start_emulators.py --stop
```

#### Step 4: Run Requestry
```bash
# Run with emulator mode enabled
uv run requestry \
    --url https://requestryadmin.barnsley.gov.uk/ \
    --username test_user \
    --password test_password \
    --log-level DEBUG
```

### Emulator Configuration

#### Environment Variables
The emulator system uses these environment variables for configuration:

**Emulator Control:**
- `USE_CLOUD_EMULATORS=true` - Enable emulator mode
- `REQUESTRY_EMULATOR_MODE=true` - Alternative emulator mode flag
- `GOOGLE_CLOUD_PROJECT=emulator-project` - Mock project ID

**Service Endpoints:**
- `DATASTORE_EMULATOR_HOST=localhost:8081` - Datastore emulator endpoint
- `FIRESTORE_EMULATOR_HOST=localhost:8080` - Firestore emulator endpoint
- `PUBSUB_EMULATOR_HOST=localhost:8085` - Pub/Sub emulator endpoint

**Mock Configuration:**
- `GOOGLE_APPLICATION_CREDENTIALS=""` - Clears real credentials
- `GOOGLE_DRIVE_FOLDER_ID=mock-folder-id` - Mock Drive folder
- `GOOGLE_USER_IMPERSONATE=test-user@example.com` - Mock user email

#### Data Storage
When running in emulator mode, all data is stored locally:

**Mock Spreadsheets:**
- Location: `./emulator_data/sheets/`
- Format: JSON files with spreadsheet metadata and data
- Files: `mock_spreadsheet_id.json` (metadata), `mock_spreadsheet_id_Sheet_Name.json` (data)

**Logs:**
- Location: `./emulator_data/logs/`
- File: `requestry_emulator.log` (with rotation)
- Format: Timestamp, module, level, function:line, message

**Emulator Data:**
- Location: `./emulator_data/datastore/`, `./emulator_data/pubsub/`
- Process IDs: `./emulator_data/emulator_pids.txt`

### Mock Services Behavior

#### Google Sheets Service
In emulator mode, the Google Sheets service:
- Creates local JSON files instead of real spreadsheets
- Maintains spreadsheet structure and worksheet organization
- Supports all standard operations: create, update, read, delete
- Preserves data between runs for diff tracking testing
- Logs all operations for debugging

#### Google Drive Service
The mock Drive service:
- Simulates folder and file operations
- Returns mock file IDs and URLs
- Supports shared drive operations
- No actual files are created or moved

#### Authentication
Mock authentication:
- Bypasses all Google OAuth flows
- Returns fake credentials that pass validation
- Uses mock service account email: `emulator@mock-project.iam.gserviceaccount.com`
- No network calls to Google's authentication servers

### Development Workflows

#### Testing Data Export
```bash
# Run scraper with mock data and verify JSON output
source .env.emulator
uv run requestry --url https://example.com --username test --password test

# Check generated mock spreadsheets
ls -la emulator_data/sheets/
cat emulator_data/sheets/mock_requestry_data_0.json
```

#### Testing Diff Tracking
```bash
# First run - creates baseline data
uv run requestry --url https://example.com --username test --password test

# Modify mock data or create different test scenario
# Second run - should detect changes
uv run requestry --url https://example.com --username test --password test

# Check changes data
cat emulator_data/sheets/mock_requestry_data_0_Changes.json
```

#### Debug Logging
```bash
# Enable debug logging for detailed emulator information
export LOG_LEVEL=DEBUG
uv run requestry --log-level DEBUG [other args]

# View emulator logs
tail -f emulator_data/logs/requestry_emulator.log
```

### Integration with Real Services

The emulator system is designed to seamlessly switch between emulator and production modes:

**Development Flow:**
1. **Local Development**: Use emulators for coding and initial testing
2. **Staging**: Test with real Google Cloud services in a development project
3. **Production**: Deploy to Cloud Run with production credentials

**Environment Detection:**
- The application automatically detects the environment
- No code changes required when switching between modes
- Same configuration options work in both environments

### Troubleshooting Emulators

#### Common Issues

**Emulators Won't Start:**
```bash
# Check if gcloud is installed
gcloud --version

# Check if ports are already in use
netstat -tulpn | grep :8080
netstat -tulpn | grep :8081

# Start with alternative ports
python scripts/start_emulators.py --datastore-only  # Will find available port
```

**Authentication Errors:**
```bash
# Ensure emulator mode is enabled
echo $USE_CLOUD_EMULATORS
echo $GOOGLE_APPLICATION_CREDENTIALS  # Should be empty in emulator mode

# Reset emulator environment
unset GOOGLE_APPLICATION_CREDENTIALS
export USE_CLOUD_EMULATORS=true
```

**Data Not Persisting:**
```bash
# Check emulator data directory
ls -la emulator_data/
ls -la emulator_data/sheets/

# Verify permissions
chmod -R 755 emulator_data/
```

**Port Conflicts:**
```bash
# Check what's using the ports
sudo lsof -i :8080
sudo lsof -i :8081

# Stop conflicting services or use different ports
python scripts/start_emulators.py --stop
```

#### Debug Tips
- Use `--log-level DEBUG` for detailed emulator information
- Check `emulator_data/logs/requestry_emulator.log` for emulator-specific logs
- Verify environment variables with `env | grep EMULATOR`
- Test emulator connectivity with `curl localhost:8080` (for Firestore)

### Benefits of Emulator Mode

1. **Offline Development**: Work without internet connectivity
2. **Fast Iteration**: No network latency or API quotas
3. **Safe Testing**: No risk of affecting production data
4. **Cost Savings**: No charges for API calls during development
5. **Debugging**: Full control over mock data and responses
6. **CI/CD Integration**: Run tests in automated environments without credentials


## Google Sheets Integration

### Setup Requirements
1. **Google Cloud Project** with Sheets API and Drive API enabled
2. **Service Account** with domain-wide delegation enabled
3. **Google Workspace Admin** access to configure delegation
4. **Service Account Key** downloaded as JSON file (for local development only)

### Authentication Models

#### Local Development
- Uses service account JSON key file specified in `GOOGLE_APPLICATION_CREDENTIALS`
- Requires the credentials file to be present in the local environment
- Supports user impersonation via `GOOGLE_USER_IMPERSONATE` (required for domain-wide delegation)

#### Cloud Run Deployment (Recommended)
- Uses Google Secret Manager to securely mount service account JSON key as a file
- `GOOGLE_APPLICATION_CREDENTIALS` points to mounted secret file (e.g., `/etc/secrets/credentials.json`)
- Environment automatically detected using Cloud Run-specific environment variables
- Supports user impersonation via `GOOGLE_USER_IMPERSONATE` (required for Google Workspace APIs)
- **Security Best Practice**: Credentials stored in Secret Manager, not in container or environment variables

#### Legacy Support
- Fallback support for `GOOGLE_APPLICATION_CREDENTIALS_JSON` environment variable
- Not recommended for production due to security concerns
- Use Secret Manager approach instead

### Google Cloud Console Setup
1. Create or select a Google Cloud project
2. Enable APIs: Google Sheets API, Google Drive API
3. Create a service account in "IAM & Admin" > "Service Accounts"
4. Enable "Google Workspace Domain-wide Delegation" for the service account
5. Download the service account JSON key file
6. Note the Client ID for domain-wide delegation setup

### Google Workspace Admin Setup
1. Go to Google Admin Console > Security > API controls > Domain-wide delegation
2. Add the service account Client ID with scopes:
   - `https://www.googleapis.com/auth/spreadsheets`
   - `https://www.googleapis.com/auth/drive`

### Shared Drive Support
- The service account supports both personal Google Drive and Google Shared Drives
- Shared drive access requires the service account to be added as a member
- User impersonation allows files to appear as created by the specified user

### Google Sheets Features
- **Version History**: Updates existing sheets to preserve Google Sheets' built-in version history
- **Phone Number Formatting**: Automatically formats phone numbers as strings to prevent scientific notation
- **International Phone Support**: Converts +44/44 prefixed numbers to UK format (07xxx, 01xxx, etc.)
- **Emergency Contact Preservation**: Maintains formatting for emergency contact and doctor details phone numbers
- **Value Normalization**: Consistent handling of "None", "NA", "N/A" string variants
- **Historical Changes Tracking**: Preserves complete audit trail in Changes worksheet
- **Multi-sheet Comparison**: Compares data across all worksheets for accurate diff tracking
- **Concurrent Processing**: Supports multiple workers for faster data processing
- **Pre-loading Strategy**: Loads existing Changes data before export to prevent race conditions

## Web Service Interface

### HTML Configuration Form
The web service provides a user-friendly web interface for configuring and running the scraper:
- **GET `/`**: Presents an HTML configuration form with all scraper options
- **POST `/`**: Processes form submissions and runs the scraper
- **GET `/health`**: Health check endpoint for Cloud Run

### Form Features
- **Styled Interface**: Modern HTML form with CSS styling and responsive design
- **Form Validation**: Client-side validation for required fields
- **Real-time Feedback**: JavaScript async submission with status updates
- **Password Security**: Passwords are not stored or logged
- **Progress Indicators**: Visual feedback during scraper execution

### Form Sections
1. **🔐 Authentication Settings**
   - Requestry URL (required)
   - Username and Password (required)

2. **☁️ Google Cloud Settings**
   - Google Drive Folder ID
   - User Impersonate Email
   - Google Sheets Title

3. **⚙️ Scraper Options**
   - Concurrent Workers (1-10)
   - Log Level (ERROR, WARNING, INFO, DEBUG)
   - Event ID (optional, for testing specific events)

4. **📊 Data Tracking Options**
   - Disable Diff Tracking checkbox
   - Disable Field-Level Tracking checkbox

### Form Usage
1. Navigate to the Cloud Run service URL in a web browser
2. Fill in the authentication credentials and any optional settings
3. Click "🚀 Run Scraper" to start the process
4. Monitor progress through real-time status updates
5. View results or error messages in the status area

## Google Cloud Deployment and Scheduling

### Automated Deployment Script

The project includes an automated deployment script (`deploy.py`) that handles the complete Cloud Run deployment process:

```bash
# Quick deployment
cp .env.example .env
# Edit .env with your configuration
python deploy.py
```

**What the script does:**
- ✅ Loads configuration from `.env` file
- ✅ Enables required Google Cloud APIs
- ✅ Creates/verifies service account with proper IAM roles
- ✅ Verifies permissions for existing service accounts
- ✅ Creates/updates secrets in Google Secret Manager
- ✅ Builds Docker image using Cloud Build
- ✅ Deploys to Cloud Run with proper configuration and service account
- ✅ Provides service URL and setup instructions

**Security features:**
- 🔐 Passwords stored in Secret Manager (not environment variables)
- 🔐 Service account key mounted as file (not in environment)
- 🔐 Dedicated service account with minimal required permissions
- 🔐 Automatic IAM role verification and assignment
- 🔐 Permission validation for existing service accounts
- 🔐 No sensitive data in container images

See `DEPLOYMENT.md` for detailed deployment instructions.

### Cloud Run Service
The application includes a web service wrapper (`web_service.py`) for Cloud Run deployment:
- HTTP endpoints for triggering scraper runs via web form or API
- Form-based configuration with environment variable fallbacks
- Modern web interface for non-technical users

### Deployment Steps

#### 1. Prerequisites
- Google Cloud CLI (`gcloud`) installed and authenticated
- Docker installed (for local builds)
- Google Cloud project with billing enabled
- Required APIs enabled: Cloud Run, Cloud Build, Cloud Scheduler

#### 2. Enable Required APIs
```bash
gcloud services enable run.googleapis.com
gcloud services enable cloudbuild.googleapis.com
gcloud services enable cloudscheduler.googleapis.com
gcloud services enable secretmanager.googleapis.com
```

#### 3. Setup Service Account Credentials with Secret Manager
```bash
# Create a secret for the service account JSON key
gcloud secrets create requestry-service-account-key --data-file=path/to/your/service-account-key.json

# Grant Cloud Run service account access to the secret
PROJECT_NUMBER=$(gcloud projects describe YOUR_PROJECT_ID --format="value(projectNumber)")
gcloud secrets add-iam-policy-binding requestry-service-account-key \
    --member="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" \
    --role="roles/secretmanager.secretAccessor"
```

#### 4. Build and Deploy
```bash
# Build Docker image using Cloud Build
gcloud builds submit --tag gcr.io/YOUR_PROJECT_ID/requestry

# Deploy to Cloud Run with mounted secret
gcloud run deploy requestry-scraper \
    --image gcr.io/YOUR_PROJECT_ID/requestry \
    --region europe-west2 \
    --allow-unauthenticated \
    --set-env-vars="REQUESTRY_URL=https://requestryadmin.barnsley.gov.uk/,REQUESTRY_USERNAME=your_username,REQUESTRY_PASSWORD=your_password,GOOGLE_DRIVE_FOLDER_ID=your_folder_id,GOOGLE_SHEETS_TITLE=Requestry_Data,GOOGLE_USER_IMPERSONATE=user@domain.com,GOOGLE_CLOUD_PROJECT=your_project_id,GOOGLE_APPLICATION_CREDENTIALS=/etc/secrets/credentials.json" \
    --update-secrets="/etc/secrets/credentials.json=requestry-service-account-key:latest"
```

#### 5. Test Deployment
```bash
# Get the service URL from deployment output, then trigger manually
curl -X POST https://your-service-url.run.app
```

### Automated Scheduling with Cloud Scheduler

#### Create Daily Schedule Jobs
```bash
# Morning run at 9:00 AM (UK time)
gcloud scheduler jobs create http requestry-morning \
    --schedule="0 9 * * *" \
    --uri="https://your-service-url.run.app" \
    --http-method=POST \
    --time-zone="Europe/London" \
    --description="Daily morning scrape at 9am" \
    --location=europe-west2

# Afternoon run at 4:00 PM (UK time)
gcloud scheduler jobs create http requestry-afternoon \
    --schedule="0 16 * * *" \
    --uri="https://your-service-url.run.app" \
    --http-method=POST \
    --time-zone="Europe/London" \
    --description="Daily afternoon scrape at 4pm" \
    --location=europe-west2
```

#### Verify Scheduler Jobs
```bash
# List all scheduler jobs
gcloud scheduler jobs list --location=europe-west2

# Test a job manually
gcloud scheduler jobs run requestry-morning --location=europe-west2
```

### Deployment Configuration

#### Environment Variables for Cloud Run
- `REQUESTRY_URL`: Target scraping URL
- `REQUESTRY_USERNAME`: Login username
- `REQUESTRY_PASSWORD`: Login password
- `GOOGLE_DRIVE_FOLDER_ID`: Target Google Drive folder ID
- `GOOGLE_SHEETS_TITLE`: Base title for spreadsheets
- `GOOGLE_USER_IMPERSONATE`: Email for user impersonation (required for domain-wide delegation)
- `GOOGLE_CLOUD_PROJECT`: Google Cloud project ID
- `GOOGLE_APPLICATION_CREDENTIALS`: Path to mounted service account JSON key file (e.g., `/etc/secrets/credentials.json`)

**Note**: Use Google Secret Manager to securely mount the service account JSON key. This approach is more secure than storing credentials in environment variables.

#### Service Account for Cloud Run
The Cloud Run service account needs the following roles:
- **Google Sheets API access**: Automatically granted to the default service account
- **Google Drive API access**: For accessing shared drives and folders
- **Domain-wide delegation**: If using user impersonation

**For deployment**, the deploying user/service account needs:
- Cloud Run Admin (for deployment)
- Service Account User (for running as service account)

#### Scheduler Job Configuration
- **Schedule Format**: Cron format (minute hour day month weekday)
- **Timezone**: Europe/London (adjusts for GMT/BST automatically)
- **Retry Policy**: Exponential backoff with max 5 retries
- **Timeout**: 180 seconds (3 minutes) - can be increased if needed

### Production Considerations

#### Security Best Practices
1. **Use Google Secret Manager**: Store service account JSON keys as secrets, not environment variables
   - Credentials are encrypted at rest and in transit
   - Access is controlled via IAM policies
   - Automatic secret rotation support
   - No credentials stored in container images or environment variables
2. **Least-privilege IAM roles**: Grant only necessary permissions to service accounts
3. **Enable Cloud Run security features**: Configure CPU allocation, concurrency limits, and VPC controls
4. **Monitor service logs and set up alerting**: Track authentication failures and API usage

#### Performance Optimization
1. Adjust Cloud Run memory and CPU allocation based on usage
2. Configure appropriate concurrency settings
3. Monitor cold start times and consider minimum instances
4. Use regional deployment for better performance

#### Cost Management
1. Set memory allocation to minimum required (typically 512MB-1GB)
2. Use request-based pricing for infrequent runs
3. Monitor billing and set budget alerts
4. Consider using Cloud Functions for lighter workloads

### Monitoring and Troubleshooting

#### View Logs
```bash
# View recent logs
gcloud run services logs read requestry-scraper --region=europe-west2 --limit=50

# View scheduler job logs
gcloud scheduler jobs logs read requestry-morning --location=europe-west2 --limit=10
```

#### Common Deployment Issues
1. **Permission denied**: Check IAM roles and API enablement
2. **Memory exceeded**: Increase Cloud Run memory allocation
3. **Timeout errors**: Increase Cloud Run timeout or reduce worker count
4. **Authentication failures**: Verify environment variables and service account setup
5. **Scheduler not triggering**: Check timezone, cron format, and job status

#### Health Monitoring
- Set up Cloud Monitoring alerts for failed runs
- Monitor Google Sheets quota usage
- Track Cloud Run error rates and latency
- Set up Slack/email notifications for scheduler failures

## Diff Tracking and Change Detection

### Overview
The diff tracking system implements Change Data Capture (CDC) functionality to detect and track differences between successive data extracts. This is essential for ETL workflows where you need to identify what has changed between runs.

### How It Works
1. **Record Identification**: Each record is uniquely identified by a composite key: `(event_id, booking_id, child_name)`
   - Child-level records: `(event_id, booking_id, child_name)` - matches Google Sheets export structure

2. **Multi-Sheet Comparison**: Compares current extract with **all sheets** from previous Google Sheets files (and legacy Excel files):
   - **Multi-sheet reading**: Reads all data sheets (excluding Changes sheet) for comprehensive comparison
   - **Accurate counting**: Compares complete datasets (e.g., 534 vs 534 records instead of 534 vs 39)
   - **Eliminates false positives**: Reduces false INSERT records from 905+ to 0 when data is identical

3. **Advanced Value Normalization**: 
   - **Phone number normalization**: Handles floats, strings, quoted strings, international formats (+44, 44)
   - **String equivalence**: Treats "None", "NA", "N/A", empty strings as equivalent to null
   - **Doctor details support**: Includes "Doctor details (name and phone number)" field in phone formatting
   - **Date/time consistency**: Normalizes datetime objects to date-only format for comparison

4. **Change Detection**: Compares normalized data to identify:
   - **INSERT**: New records not present in previous extract
   - **UPDATE**: Existing records with field-level changes
   - **DELETE**: Records present in previous extract but missing in current

5. **Historical Preservation**: Maintains complete audit trails:
   - **Google Sheets**: Pre-loads Changes worksheet data before export starts
   - **Legacy Excel support**: Can read existing Excel files for historical comparison
   - **No Changes Records**: Adds timestamped "NO_CHANGES" entries when no differences detected
   - **Append-only**: New changes are appended to existing historical data

6. **Cloud-First Architecture**: Direct Google Sheets data comparison without temporary file conversion:
   - **No Excel round-trip**: Compares Google Sheets data directly to avoid data fidelity issues
   - **Native format handling**: Preserves Google Sheets data types and formatting during comparison
   - **Eliminates false negatives**: Prevents "NO_CHANGES" when actual changes exist

7. **Export Integration**: Automatically adds/updates "Changes" sheet in Google Sheets exports with:
   - Timestamp of each change
   - Change type (INSERT/UPDATE/DELETE/NO_CHANGES)
   - Record identification details
   - Field-by-field change details (if enabled)
   - Complete historical audit trail

### Configuration Options
```bash
# Environment variables
ENABLE_DIFF_TRACKING=true  # Default: true
ENABLE_FIELD_LEVEL_TRACKING=true  # Default: true

# Command line options
--disable-diff-tracking  # Turn off all change detection
--disable-field-level-tracking  # Only track record-level changes
```

### Use Cases
- **Data Auditing**: Track when customer information changes
- **Compliance**: Maintain audit trails for regulatory requirements
- **Monitoring**: Identify unexpected data changes or system issues
- **Analytics**: Understand data evolution patterns over time
- **Debugging**: Investigate data discrepancies between runs

### Example Output
The Changes sheet includes columns like:
- `Timestamp`: When the change was detected
- `Change Type`: INSERT, UPDATE, DELETE, or NO_CHANGES
- `Event ID`, `Booking ID`, `Child Name`: Record identification
- `Record Type`: "Child" (matches Google Sheets export structure)
- `Field Name`: Which field changed (for UPDATEs)
- `Old Value`, `New Value`: Before and after values (with normalized phone formats)

### Advanced Features
- **Phone Number Normalization**: Converts all phone formats to consistent UK format:
  - Float `7450214749.0` → String `'07450214749'`
  - International `+447450214749` → UK `'07450214749'`
  - International `447450214749` → UK `'07450214749'`
  - Missing leading zero `7450214749` → UK `'07450214749'`
- **String Normalization**: Treats these as equivalent to `None`:
  - Empty strings `""`
  - String variants: `"None"`, `"none"`, `"NULL"`, `"null"`, `"N/A"`, `"n/a"`, `"NA"`, `"na"`
- **Multi-Format Support**: Handles data from legacy Excel files (strings) and Google Sheets (integers/floats)
- **Zero False Positives**: Improved comparison logic eliminates incorrect change detection

### Performance Considerations
- **Minimal Overhead**: Diff tracking adds minimal overhead to the scraping process
- **Memory Efficient**: Previous file comparison is memory-efficient using pandas
- **Multi-sheet Reading**: Reads all data sheets for comprehensive comparison (improved accuracy)
- **Configurable Tracking**: Field-level tracking can be disabled for large datasets if needed
- **Recent Comparison Only**: Only the most recent file/spreadsheet is used for comparison (not full history)
- **Smart Google Sheets Access**: Downloads only necessary data for diff analysis (excludes Changes sheet)
- **Pre-loading Strategy**: Loads existing Changes data before export to prevent file access conflicts
- **Accurate Metrics**: True comparison counts (e.g., 534 vs 534 instead of 534 vs 39)

### Google Sheets Integration
The diff tracking system fully integrates with Google Sheets exports:
- **Previous Data Detection**: Automatically finds existing spreadsheets by title
- **Multi-worksheet Download**: Downloads previous data from **all worksheets** (excluding Changes sheet)
- **Changes Worksheet Management**: Creates or updates dedicated "Changes" worksheet with historical preservation
- **Pre-loading Strategy**: Loads existing Changes data **before** export starts to prevent race conditions
- **Version Preservation**: Updates existing spreadsheets to maintain Google Sheets version history
- **Phone Number Consistency**: Ensures phone numbers from Google Sheets (integers) match current data (strings)
- **Value Normalization**: Handles Google Sheets datetime formats and null value variants
- **Case-Insensitive Matching**: Finds Changes worksheet regardless of case ("Changes", "changes")
- **Error Handling**: Graceful fallback if Google Sheets API is unavailable

### Rate Limiting and Performance
Google Sheets API has strict rate limits. The system implements comprehensive rate limiting:
- **Automatic Rate Limiting**: 0.75 second delay between API calls (80 requests/minute)
- **Exponential Backoff**: Automatic retry with exponential backoff on rate limit errors
- **Batch Operations**: Large datasets (>1000 rows) use batch updates to reduce API calls
- **Smart Retry Logic**: Detects quota exceeded errors and retries automatically
- **Quota Management**: Conservative rate limiting to stay well within Google's limits

#### Rate Limiting Features
- **Write Request Limits**: 100 requests/minute (we use 80 for safety margin)
- **Retry Strategy**: Up to 5 attempts with exponential backoff (2s, 4s, 8s, 16s, 32s)
- **Error Detection**: Automatic detection of HTTP 429 and quota exceeded errors
- **Batch Processing**: Automatically splits large updates into 1000-row batches
- **Graceful Degradation**: Continues operation even if some API calls fail


## Troubleshooting

### Common Issues
1. **Login failures**: Check REQUESTRY_USERNAME and REQUESTRY_PASSWORD environment variables
2. **Parsing errors**: Use --log-level DEBUG to see detailed extraction information
3. **Performance issues**: Adjust --workers parameter based on system capabilities
5. **Google Sheets authentication**: Verify service account JSON file and domain-wide delegation setup
6. **Drive quota errors**: Check Google Drive storage quota or service account permissions
7. **Shared drive access**: Ensure service account is added to shared drive with appropriate permissions
8. **Google Sheets rate limiting**: API quota exceeded errors are automatically handled with retry logic
9. **Large dataset exports**: Use batch processing (automatically enabled for >1000 rows)
10. **Slow Google Sheets operations**: Rate limiting adds ~0.75s delay between API calls for compliance

### Debugging Tips
- Use --log-level DEBUG for comprehensive troubleshooting
- Single event testing: --event-id for focused debugging
- Check network connectivity and server response times
- Monitor memory usage with high worker counts
- For Google Sheets issues, verify service account email and permissions
- **Phone number issues**: Check for format inconsistencies in Google Sheets data
- **False positive changes**: Verify multi-sheet reading is working (check log for "Loading sheet" messages)
- **Changes sheet issues**: Look for "Pre-loaded X existing change records" in logs
- **Value normalization**: Enable DEBUG logging to see field-by-field comparison details

### Recent Improvements (Latest Version)
- **Fixed multi-sheet diff tracking**: Now reads all sheets from previous exports instead of just the first sheet
- **Enhanced phone number normalization**: Supports international formats (+44, 44) and handles all data types
- **Historical Changes preservation**: Maintains complete audit trail across runs for Google Sheets
- **Zero false positives**: Improved comparison logic eliminates incorrect change detection
- **Google Sheets integration**: Pre-loading strategy prevents race conditions in Changes worksheet
- **String value consistency**: Treats "None", "NA", "N/A" variants as equivalent to null values
- **Code quality**: All style issues resolved with ruff linting compliance