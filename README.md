# Requestry - Cloud-First Event Booking Data Extraction

A **cloud-first Python application** for extracting and parsing event booking data from HTML pages and exporting to Google Sheets. This project runs exclusively in Google Cloud Run environments and provides robust data extraction capabilities for event management systems.

## Features

- **Event Parsing**: Extract event information from listing pages
- **Booking Parsing**: Parse booking details by status (Confirmed, Pending, Cancelled, Waiting List)
- **Child Data Extraction**: Comprehensive child attendee information parsing
- **Async Performance**: Concurrent processing with configurable worker count
- **Data Type Conversion**: Automatic conversion of dates and times to Python objects
- **Error Handling**: Robust error handling with retry logic and exponential backoff
- **Type Safety**: Full type annotations throughout the codebase
- **Comprehensive Logging**: Debug logging throughout the parsing pipeline
- **Dry-Run Mode**: Preview data with detailed statistics before export
- **Single Event Processing**: Target specific events for testing and debugging
- **Google Sheets Export**: Export directly to Google Sheets with automatic versioning
- **Google Cloud Ready**: Optimized for deployment as cron jobs on Google Cloud Platform
- **Advanced Diff Tracking**: Change Data Capture (CDC) with 100% accuracy and historical preservation
- **Phone Number Normalization**: Handles UK, international (+44, 44), and various data formats consistently
- **Multi-sheet Comparison**: Reads all Google Sheets data (and legacy Excel files) for comprehensive change detection
- **Zero False Positives**: Improved comparison logic eliminates incorrect change detection

## Project Structure

```
requestry/
├── src/requestry/
│   ├── __init__.py
│   ├── models.py              # Data models (Event, Booking, Child)
│   ├── parser.py              # HTML parsing logic with debug logging
│   ├── app.py                 # Application entry point with async support
│   ├── config.py              # Configuration and credential validation
│   ├── google_sheets_exporter.py  # Google Sheets export with enhanced dry-run mode
│   ├── scraper.py             # Web scraping with sync/async support
│   ├── services.py            # HTTP services with retry logic
│   ├── datetime_parser.py     # Date/time parsing utilities
│   ├── diff_tracker.py        # Change Data Capture (CDC) with advanced normalization
│   ├── google_sheets_service.py   # Google Sheets API service with rate limiting
│   ├── cache.py               # Parquet caching for testing performance
│   ├── cloud_config.py        # Google Cloud configuration and detection
│   ├── cloud_error_handler.py # Cloud-specific error handling
│   ├── web_service.py         # HTTP service wrapper for Cloud Run
│   └── utils.py               # Utility functions
├── tests/
│   ├── __init__.py
│   └── test_parser.py     # Comprehensive test suite
├── CLAUDE.md                      # Development guidance for Claude Code
├── TODO.md                        # Feature tracking and improvements
├── GOOGLE_CLOUD_DEPLOYMENT.md     # Google Cloud deployment guide
├── pyproject.toml                 # Project configuration
└── README.md                     # This file
```

## Installation

This project uses `uv` for dependency management. To install:

```bash
# Clone the repository
git clone <repository-url>
cd requestry

# Install dependencies
uv sync

# Activate virtual environment
source .venv/bin/activate  # On Unix/macOS
# or
.venv\Scripts\activate     # On Windows
```

## Usage

### Command Line Options

The scraper can be run with various options:

```bash
# Run scraper for all events (async with 5 workers by default)
uv run requestry

# Run scraper with custom number of concurrent workers
uv run requestry --workers 10

# Run synchronous scraper (single worker)
uv run requestry --workers 1

# Run scraper for a specific event ID only
uv run requestry --event-id 48139

# Run with dry-run mode (show detailed data summary instead of creating Google Sheets file)
uv run requestry --dry-run

# Run with debug logging
uv run requestry --log-level DEBUG

# Combine options for testing
uv run requestry --event-id 48139 --dry-run --log-level DEBUG --workers 3

# Cloud-first application - Google Sheets export is built-in (requires Google Cloud Run)
uv run requestry --workers 6

# Export specific event to Google Sheets  
uv run requestry --event-id 48144 --workers 6

# Diff tracking options
uv run requestry --dry-run  # Shows diff summary if previous extract exists
uv run requestry --disable-diff-tracking  # Disable change detection
uv run requestry --disable-field-level-tracking  # Only track record-level changes

# Parquet caching for faster testing
export ENABLE_PARQUET_CACHE=true
uv run requestry --dry-run  # First run saves to cache
uv run requestry --dry-run  # Subsequent runs load from cache (faster)
uv run requestry --clear-cache --dry-run  # Clear cache and run fresh
```

### Environment Setup

Before running the scraper, set up your credentials:

```bash
# Set environment variables for scraping
export REQUESTRY_USERNAME="your_username"
export REQUESTRY_PASSWORD="your_password"

# For Google Sheets export (optional)
export GOOGLE_SHEETS_CREDENTIALS_PATH="/path/to/service-account.json"
export GOOGLE_DRIVE_FOLDER_ID="your_folder_id"
export GOOGLE_SHEETS_TITLE="Requestry_Data"
export GOOGLE_USER_IMPERSONATE="user@domain.com"
export GOOGLE_CLOUD_PROJECT="your-project-id"

# Diff tracking configuration (optional)
export ENABLE_DIFF_TRACKING=true  # Enable/disable diff tracking (default: true)
export ENABLE_FIELD_LEVEL_TRACKING=true  # Enable field-level change tracking (default: true)

# Parquet caching configuration (optional)
export ENABLE_PARQUET_CACHE=true  # Enable parquet file caching for faster testing (default: false)
export PARQUET_CACHE_FILE=requestry_cache.parquet  # Cache file path (default: requestry_cache.parquet)

# Or create a .env file
echo "REQUESTRY_USERNAME=your_username" > .env
echo "REQUESTRY_PASSWORD=your_password" >> .env
echo "GOOGLE_SHEETS_CREDENTIALS_PATH=/path/to/service-account.json" >> .env
echo "GOOGLE_DRIVE_FOLDER_ID=your_folder_id" >> .env
echo "GOOGLE_USER_IMPERSONATE=user@domain.com" >> .env
echo "GOOGLE_CLOUD_PROJECT=your-project-id" >> .env
echo "ENABLE_DIFF_TRACKING=true" >> .env
echo "ENABLE_PARQUET_CACHE=true" >> .env
```

### Basic Event Parsing

```python
from bs4 import BeautifulSoup
from requestry.parser import parse_events
from requestry.models import Event

# Parse events from HTML
with open("events.html", "r") as f:
    soup = BeautifulSoup(f.read(), "lxml")

events = list(parse_events(soup))
for event in events:
    print(f"Event: {event.name} on {event.date}")
```

### Booking Parsing

```python
from requestry.parser import parse_bookings, parse_booking_details
from requestry.models import Booking

# Parse bookings by status
bookings = list(parse_bookings(soup, "Confirmed"))

# Parse detailed booking information
booking = Booking(booking_id=12345)
parse_booking_details(soup, booking)
print(f"Customer: {booking.customer_name}")
print(f"Children: {len(booking.children)}")
```

### Data Models

The library provides three main data models:

#### Event
```python
@dataclass
class Event:
    event_id: int
    name: str | None = None
    date: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    start_time: str | None = None
    end_time: str | None = None
    venue: str | None = None
    location: str | None = None
    bookings: list[Booking] = field(default_factory=list)
```

#### Booking
```python
@dataclass
class Booking:
    booking_id: int
    customer_name: str | None = None
    tickets: int | None = None
    address: str | None = None
    email: str | None = None
    phone: str | None = None
    booking_date: datetime | None = None
    booking_status: str | None = None
    paid_status: str | None = None
    children: list[Child] = field(default_factory=list)
```

#### Child
```python
@dataclass
class Child:
    name: str | None = None
    date_of_birth: date | None = None
    gender: str | None = None
    medical_conditions: str | None = None
    special_requirements: str | None = None
    check_in_time: str | None = None
    attendee_data: dict[str, str] = field(default_factory=dict)
```

## Testing

The project includes a comprehensive test suite with 89% code coverage:

```bash
# Run all tests
uv run pytest

# Run tests with coverage
uv run pytest --cov=src/requestry --cov-report=term-missing

# Run specific test file
uv run pytest tests/test_parser.py -v
```

### Test Coverage

- **Event Parsing**: Tests for parsing event lists and details
- **Booking Parsing**: Tests for all booking statuses and edge cases
- **Child Data**: Tests for child information extraction
- **Error Handling**: Tests for malformed HTML and edge cases
- **Data Type Conversion**: Tests for date/time parsing

## Performance

### Async Processing

The scraper supports both synchronous and asynchronous processing:

- **Concurrent Event Processing**: Multiple events processed simultaneously
- **Concurrent Booking Processing**: All bookings within an event processed in parallel
- **Configurable Workers**: Control concurrency with `--workers` parameter
- **Semaphore Protection**: Prevents overwhelming the server
- **Automatic Fallback**: Uses sync mode when `--workers=1`

### Reliability Features

- **Retry Logic**: Automatic retry with exponential backoff for network errors
- **Credential Validation**: Pre-flight validation of environment variables
- **Comprehensive Error Handling**: Graceful handling of parsing and network errors
- **Debug Logging**: Detailed logging for troubleshooting extraction issues

### Google Sheets Integration

- **Version History**: Updates existing sheets to preserve Google Sheets' built-in version history
- **Service Account Authentication**: Secure authentication with domain-wide delegation
- **User Impersonation**: Files appear as created by the specified user
- **Shared Drive Support**: Works with both personal drives and Google Shared Drives
- **Phone Number Formatting**: Preserves phone numbers as strings to prevent scientific notation
- **International Phone Support**: Converts +44/44 prefixed numbers to UK format automatically
- **Enhanced Value Normalization**: Consistent handling of "None", "NA", "N/A" string variants
- **Historical Changes Tracking**: Maintains complete audit trail in Changes worksheet
- **Multi-sheet Comparison**: Accurate diff tracking across all worksheets
- **Cloud Environment Detection**: Automatically enables Google Sheets mode in Google Cloud
- **Folder Organization**: Organize sheets in specific Google Drive folders
- **Rate Limiting**: Comprehensive API rate limiting with automatic retry logic

## Development

### Code Style

The project follows Python best practices:
- Type annotations for all functions and classes
- Comprehensive docstrings following PEP 257
- Error handling with proper logging
- Modular design with clear separation of concerns
- Async/await patterns for concurrent processing

### Adding New Features

1. Create feature branch
2. Add tests first (TDD approach)
3. Implement functionality
4. Ensure all tests pass
5. Update documentation
6. Commit changes with meaningful messages

### Troubleshooting

#### Common Issues

1. **Login Failures**: Check `REQUESTRY_USERNAME` and `REQUESTRY_PASSWORD` environment variables
2. **Parsing Errors**: Use `--log-level DEBUG` to see detailed extraction information
3. **Performance Issues**: Adjust `--workers` parameter based on system capabilities
4. **Data Validation**: Use `--dry-run` to preview data before export

#### Debugging Tips

- Use `--dry-run` with `--log-level DEBUG` for comprehensive troubleshooting
- Single event testing: `--event-id` for focused debugging
- Monitor network connectivity and server response times
- Check memory usage with high worker counts
- **Diff tracking debugging**: Use `--dry-run` to see diff summary without creating files
- **Phone number issues**: Check for format inconsistencies in Google Sheets data
- **False positive changes**: Verify multi-sheet reading is working (check log for "Loading sheet" messages)
- **Changes sheet issues**: Look for "Pre-loaded X existing change records" in logs
- **Value normalization**: Enable DEBUG logging to see field-by-field comparison details

## Google Cloud Deployment

### Quick Deployment Guide

#### 1. Prerequisites
- Google Cloud CLI installed and authenticated
- Google Cloud project with billing enabled
- Required APIs enabled: Cloud Run, Cloud Build, Cloud Scheduler

#### 2. Enable APIs
```bash
gcloud services enable run.googleapis.com cloudbuild.googleapis.com cloudscheduler.googleapis.com
```

#### 3. Build and Deploy
```bash
# Build Docker image
gcloud builds submit --tag gcr.io/YOUR_PROJECT_ID/requestry

# Deploy to Cloud Run
gcloud run deploy requestry-scraper \
    --image gcr.io/YOUR_PROJECT_ID/requestry \
    --region europe-west2 \
    --allow-unauthenticated \
    --set-env-vars="REQUESTRY_URL=https://requestryadmin.barnsley.gov.uk/,REQUESTRY_USERNAME=your_username,REQUESTRY_PASSWORD=your_password,GOOGLE_SHEETS_CREDENTIALS_PATH=requestry-credentials.json,GOOGLE_DRIVE_FOLDER_ID=your_folder_id,GOOGLE_SHEETS_TITLE=Requestry_Data,GOOGLE_USER_IMPERSONATE=user@domain.com,GOOGLE_CLOUD_PROJECT=your_project_id"
```

#### 4. Schedule Automated Runs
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

#### 5. Verify Deployment
```bash
# Test manual trigger
curl -X POST https://your-service-url.run.app

# List scheduler jobs
gcloud scheduler jobs list --location=europe-west2

# View logs
gcloud run services logs read requestry-scraper --region=europe-west2 --limit=20
```

### Production Features
- **Automated Scheduling**: Runs twice daily at 9am and 4pm UK time
- **Google Sheets Integration**: Automatic export with user impersonation
- **Version History**: Preserves Google Sheets built-in version history
- **Error Handling**: Comprehensive retry logic and error reporting
- **Monitoring**: Cloud Run logs and Cloud Scheduler job status
- **Security**: Service account authentication and domain-wide delegation

See [CLAUDE.md](CLAUDE.md) for comprehensive deployment instructions, including:
- Detailed step-by-step setup
- Google Workspace domain-wide delegation configuration
- Service account and IAM setup
- Advanced scheduling options
- Production considerations and monitoring
- Troubleshooting common deployment issues

### Dependencies

- **beautifulsoup4**: HTML parsing
- **lxml**: XML/HTML parser backend
- **httpx**: HTTP client for sync/async requests
- **loguru**: Comprehensive logging
- **tenacity**: Retry logic with exponential backoff
- **pandas**: Data manipulation for Google Sheets export and diff tracking
- **pyarrow**: Parquet file support for caching
- **gspread**: Google Sheets API client
- **google-api-python-client**: Google Drive API for shared drive support
- **google-auth**: OAuth2 authentication for Google services
- **python-dotenv**: Environment variable management
- **pytest**: Testing framework
- **pytest-cov**: Coverage reporting

### Recent Improvements

- **Fixed multi-sheet diff tracking**: Now reads all sheets from previous exports instead of just the first sheet, eliminating 905+ false positive INSERT records
- **Enhanced phone number normalization**: Supports international formats (+44, 44) and handles all data types (floats, strings, integers)
- **Historical Changes preservation**: Maintains complete audit trail across runs for Google Sheets
- **Zero false positives**: Improved comparison logic eliminates incorrect change detection (reduced from 129 false changes to 0)
- **Google Sheets integration**: Pre-loading strategy prevents race conditions in Changes worksheet
- **String value consistency**: Treats "None", "NA", "N/A" variants as equivalent to null values
- **Advanced value normalization**: Comprehensive phone number and datetime handling across different data sources
- **Code quality**: All style issues resolved with ruff linting compliance

## License

[Add your license information here]

## Contributing

[Add contribution guidelines here]