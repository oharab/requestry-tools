# Requestry - Event Booking Data Extraction

A Python library for extracting and parsing event booking data from HTML pages. This project provides robust data extraction capabilities for event management systems.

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

## Project Structure

```
requestry/
├── src/requestry/
│   ├── __init__.py
│   ├── models.py          # Data models (Event, Booking, Child)
│   ├── parser.py          # HTML parsing logic with debug logging
│   ├── app.py             # Application entry point with async support
│   ├── config.py          # Configuration and credential validation
│   ├── excel_exporter.py  # Excel export with enhanced dry-run mode
│   ├── scraper.py         # Web scraping with sync/async support
│   ├── services.py        # HTTP services with retry logic
│   ├── datetime_parser.py # Date/time parsing utilities
│   └── utils.py           # Utility functions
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

# Run with dry-run mode (show detailed data summary instead of creating Excel file)
uv run requestry --dry-run

# Run with debug logging
uv run requestry --log-level DEBUG

# Combine options for testing
uv run requestry --event-id 48139 --dry-run --log-level DEBUG --workers 3

# Export to Google Sheets instead of Excel
uv run requestry --google-sheets --workers 6

# Export specific event to Google Sheets
uv run requestry --google-sheets --event-id 48144 --workers 6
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

# Or create a .env file
echo "REQUESTRY_USERNAME=your_username" > .env
echo "REQUESTRY_PASSWORD=your_password" >> .env
echo "GOOGLE_SHEETS_CREDENTIALS_PATH=/path/to/service-account.json" >> .env
echo "GOOGLE_DRIVE_FOLDER_ID=your_folder_id" >> .env
echo "GOOGLE_USER_IMPERSONATE=user@domain.com" >> .env
echo "GOOGLE_CLOUD_PROJECT=your-project-id" >> .env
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
- **Cloud Environment Detection**: Automatically enables Google Sheets mode in Google Cloud
- **Folder Organization**: Organize sheets in specific Google Drive folders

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
- **pandas**: Data manipulation for Excel export
- **openpyxl**: Excel file generation
- **gspread**: Google Sheets API client
- **google-api-python-client**: Google Drive API for shared drive support
- **google-auth**: OAuth2 authentication for Google services
- **python-dotenv**: Environment variable management
- **pytest**: Testing framework
- **pytest-cov**: Coverage reporting

## License

[Add your license information here]

## Contributing

[Add contribution guidelines here]