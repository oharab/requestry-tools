# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Requestry is a Python library for extracting and parsing event booking data from HTML pages. It provides robust data extraction capabilities for event management systems, focusing on scraping event information, bookings, and attendee details.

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
- **Multi-sheet comparison**: Reads and compares all Excel sheets (not just the first sheet)
- **Comprehensive phone normalization**: Handles UK, international (+44, 44), and various formats
- **Value normalization**: Treats "None", "NA", "N/A" strings as equivalent to null values
- **Historical preservation**: Maintains historical Changes sheet data between runs
- Tracks field-level changes for detailed audit trails
- Exports changes to a dedicated "Changes" sheet in Excel and Google Sheets outputs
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

# Run the application
uv run requestry --help

# Run scraper for all events (async with 5 workers by default)
uv run requestry

# Run scraper with custom number of concurrent workers
uv run requestry --workers 10

# Run synchronous scraper (single worker)
uv run requestry --workers 1

# Run scraper for specific event ID (useful for testing)
uv run requestry --event-id 48139

# Run with dry-run mode (show detailed data summary instead of creating Excel file)
uv run requestry --dry-run

# Run with debug logging
uv run requestry --log-level DEBUG

# Export to Google Sheets (requires Google Cloud setup)
uv run requestry --google-sheets --workers 6

# Export to Google Sheets for specific event
uv run requestry --google-sheets --event-id 48144 --workers 6

# Combine options for testing
uv run requestry --event-id 48139 --dry-run --log-level DEBUG --workers 3

# Diff tracking options
uv run requestry --dry-run  # Shows diff summary if previous extract exists
uv run requestry --disable-diff-tracking  # Disable change detection
uv run requestry --disable-field-level-tracking  # Only track record-level changes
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

### Export Functionality
- **Excel export** via `excel_exporter.py` using pandas and openpyxl
- **Google Sheets export** via `google_sheets_exporter.py` and `google_sheets_service.py`
- Enhanced dry-run mode with detailed statistics, event breakdowns, and sample data display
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
- **loguru**: Comprehensive logging throughout the application
- **httpx**: HTTP client for both sync and async web requests
- **pandas + openpyxl**: Excel export functionality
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

### Environment Variables
```bash
# Required for scraping
REQUESTRY_URL=https://requestryadmin.barnsley.gov.uk/
REQUESTRY_USERNAME=your_username
REQUESTRY_PASSWORD=your_password

# Google Sheets export (optional)
GOOGLE_SHEETS_CREDENTIALS_PATH=requestry-credentials.json
GOOGLE_DRIVE_FOLDER_ID=your_drive_folder_id
GOOGLE_SHEETS_TITLE=Requestry_Data
GOOGLE_USER_IMPERSONATE=user@domain.com
GOOGLE_CLOUD_PROJECT=your-project-id

# Diff tracking configuration (optional)
ENABLE_DIFF_TRACKING=true  # Enable/disable diff tracking (default: true)
ENABLE_FIELD_LEVEL_TRACKING=true  # Enable field-level change tracking (default: true)

# Parquet caching configuration (optional)
ENABLE_PARQUET_CACHE=true  # Enable parquet file caching for faster testing (default: false)
PARQUET_CACHE_FILE=requestry_cache.parquet  # Cache file path (default: requestry_cache.parquet)
```

### Command Line Options
- `--workers N`: Number of concurrent workers (default: 5)
- `--event-id ID`: Process only specific event ID
- `--dry-run`: Display data summary instead of creating Excel file
- `--google-sheets`: Export to Google Sheets instead of Excel
- `--log-level LEVEL`: Set logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
- `--disable-diff-tracking`: Disable change detection and diff tracking
- `--disable-field-level-tracking`: Only track record-level changes (not field-level)
- `--clear-cache`: Clear the parquet cache file before running

## Google Sheets Integration

### Setup Requirements
1. **Google Cloud Project** with Sheets API and Drive API enabled
2. **Service Account** with domain-wide delegation enabled
3. **Google Workspace Admin** access to configure delegation
4. **Service Account Key** downloaded as JSON file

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

## Google Cloud Deployment and Scheduling

### Cloud Run Deployment
The application includes a web service wrapper (`web_service.py`) for Google Cloud Run deployment:
- HTTP endpoints for triggering scraper runs
- Automatic Google Sheets mode in cloud environment
- Configurable via query parameters (workers, event_id, dry_run, log_level)
- Environment variable configuration for credentials and settings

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
```

#### 3. Build and Deploy
```bash
# Build Docker image using Cloud Build
gcloud builds submit --tag gcr.io/YOUR_PROJECT_ID/requestry

# Deploy to Cloud Run
gcloud run deploy requestry-scraper \
    --image gcr.io/YOUR_PROJECT_ID/requestry \
    --region europe-west2 \
    --allow-unauthenticated \
    --set-env-vars="REQUESTRY_URL=https://requestryadmin.barnsley.gov.uk/,REQUESTRY_USERNAME=your_username,REQUESTRY_PASSWORD=your_password,GOOGLE_SHEETS_CREDENTIALS_PATH=requestry-credentials.json,GOOGLE_DRIVE_FOLDER_ID=your_folder_id,GOOGLE_SHEETS_TITLE=Requestry_Data,GOOGLE_USER_IMPERSONATE=user@domain.com,GOOGLE_CLOUD_PROJECT=your_project_id"
```

#### 4. Test Deployment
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
- `GOOGLE_SHEETS_CREDENTIALS_PATH`: Path to service account JSON (should be in container)
- `GOOGLE_DRIVE_FOLDER_ID`: Target Google Drive folder ID
- `GOOGLE_SHEETS_TITLE`: Base title for spreadsheets
- `GOOGLE_USER_IMPERSONATE`: Email for user impersonation
- `GOOGLE_CLOUD_PROJECT`: Google Cloud project ID

#### Service Account for Cloud Run
The service account needs the following roles:
- Cloud Run Admin (for deployment)
- Service Account User (for running as service account)
- Storage Admin (for accessing credentials file)

#### Scheduler Job Configuration
- **Schedule Format**: Cron format (minute hour day month weekday)
- **Timezone**: Europe/London (adjusts for GMT/BST automatically)
- **Retry Policy**: Exponential backoff with max 5 retries
- **Timeout**: 180 seconds (3 minutes) - can be increased if needed

### Production Considerations

#### Security Best Practices
1. Store credentials securely using Google Secret Manager
2. Use least-privilege IAM roles
3. Enable Cloud Run security features (CPU allocation, concurrency limits)
4. Monitor service logs and set up alerting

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
   - Child-level records: `(event_id, booking_id, child_name)` - matches Excel export structure

2. **Multi-Sheet Comparison**: Compares current extract with **all sheets** from previous Excel/Google Sheets files:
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
   - **Excel**: Pre-loads existing Changes sheet before writing new file
   - **Google Sheets**: Pre-loads Changes worksheet data before export starts
   - **No Changes Records**: Adds timestamped "NO_CHANGES" entries when no differences detected
   - **Append-only**: New changes are appended to existing historical data

6. **Export Integration**: Automatically adds/updates "Changes" sheet in both Excel and Google Sheets exports with:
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
--dry-run  # Shows diff summary without creating files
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
- `Record Type`: "Child" (matches Excel export structure)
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
- **Multi-Format Support**: Handles data from Excel (strings) and Google Sheets (integers/floats)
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

## Parquet Caching for Testing

### Overview
The parquet caching system allows you to save scraped data to a local parquet file for faster testing and development. When enabled, the scraper will:
1. Check for an existing cache file before running
2. Load data from cache if available (skipping the scraping process)
3. Save freshly scraped data to cache for future use

This significantly speeds up testing workflows by avoiding repeated network requests to the same data.

### Configuration
Enable parquet caching by setting the environment variable:
```bash
ENABLE_PARQUET_CACHE=true
```

Optionally specify a custom cache file path:
```bash
PARQUET_CACHE_FILE=custom_cache.parquet
```

### Usage Examples

#### Enable Caching for Testing
```bash
# Set environment variable
export ENABLE_PARQUET_CACHE=true

# First run - scrapes data and saves to cache
uv run requestry --dry-run --log-level DEBUG

# Subsequent runs - loads from cache (much faster)
uv run requestry --dry-run --log-level DEBUG
```

#### Clear Cache When Needed
```bash
# Clear cache and run fresh scrape
uv run requestry --clear-cache --dry-run

# Or manually delete the cache file
rm requestry_cache.parquet
```

#### Cache for Specific Event Testing
```bash
export ENABLE_PARQUET_CACHE=true

# Cache specific event data
uv run requestry --event-id 48139 --dry-run

# Test different export formats with cached data
uv run requestry --google-sheets --dry-run
uv run requestry --disable-diff-tracking --dry-run
```

### Cache File Format
- **Format**: Apache Parquet (compressed, columnar storage)
- **Dependency**: Requires `pyarrow` package (automatically installed)
- **Structure**: Flattened data similar to Excel export format
- **Size**: Typically much smaller than JSON/CSV equivalents
- **Compatibility**: Can be read by pandas, Apache Spark, and other analytics tools

### Development Workflow Benefits
1. **Faster Iteration**: Skip network requests during development
2. **Offline Testing**: Test export logic without server access
3. **Consistent Data**: Same dataset for reproducible testing
4. **Format Testing**: Test different output formats quickly
5. **Debug Friendly**: Inspect cached data with pandas

### Cache Limitations
- Cache is based on successful scraper runs only
- No automatic cache invalidation (manual clearing required)
- Single cache file per configuration (not per event)
- Cache doesn't include real-time server state changes

## Troubleshooting

### Common Issues
1. **Login failures**: Check REQUESTRY_USERNAME and REQUESTRY_PASSWORD environment variables
2. **Parsing errors**: Use --log-level DEBUG to see detailed extraction information
3. **Performance issues**: Adjust --workers parameter based on system capabilities
4. **Data validation**: Use --dry-run to preview data before export
5. **Google Sheets authentication**: Verify service account JSON file and domain-wide delegation setup
6. **Drive quota errors**: Check Google Drive storage quota or service account permissions
7. **Shared drive access**: Ensure service account is added to shared drive with appropriate permissions
8. **Google Sheets rate limiting**: API quota exceeded errors are automatically handled with retry logic
9. **Large dataset exports**: Use batch processing (automatically enabled for >1000 rows)
10. **Slow Google Sheets operations**: Rate limiting adds ~0.75s delay between API calls for compliance

### Debugging Tips
- Use --dry-run with --log-level DEBUG for comprehensive troubleshooting
- Single event testing: --event-id for focused debugging
- Check network connectivity and server response times
- Monitor memory usage with high worker counts
- For Google Sheets issues, verify service account email and permissions
- **Diff tracking debugging**: Use --dry-run to see diff summary without creating files
- **Phone number issues**: Check for format inconsistencies between Excel/Google Sheets
- **False positive changes**: Verify multi-sheet reading is working (check log for "Loading sheet" messages)
- **Changes sheet issues**: Look for "Pre-loaded X existing change records" in logs
- **Value normalization**: Enable DEBUG logging to see field-by-field comparison details

### Recent Improvements (Latest Version)
- **Fixed multi-sheet diff tracking**: Now reads all Excel sheets instead of just the first sheet
- **Enhanced phone number normalization**: Supports international formats (+44, 44) and handles all data types
- **Historical Changes preservation**: Maintains complete audit trail across runs for both Excel and Google Sheets
- **Zero false positives**: Improved comparison logic eliminates incorrect change detection
- **Google Sheets integration**: Pre-loading strategy prevents race conditions in Changes worksheet
- **String value consistency**: Treats "None", "NA", "N/A" variants as equivalent to null values
- **Code quality**: All style issues resolved with ruff linting compliance