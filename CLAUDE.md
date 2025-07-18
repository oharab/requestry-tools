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

# Combine options for testing
uv run requestry --event-id 48139 --dry-run --log-level DEBUG --workers 3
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
- Excel export via `excel_exporter.py` using pandas and openpyxl
- Enhanced dry-run mode with detailed statistics, event breakdowns, and sample data display
- Null-safe sheet naming with fallback to Event_ID format
- Comprehensive data validation to prevent export errors

## Dependencies
- **beautifulsoup4 + lxml**: HTML parsing
- **loguru**: Comprehensive logging throughout the application
- **httpx**: HTTP client for both sync and async web requests
- **pandas + openpyxl**: Excel export functionality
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
REQUESTRY_USERNAME=your_username
REQUESTRY_PASSWORD=your_password
```

### Command Line Options
- `--workers N`: Number of concurrent workers (default: 5)
- `--event-id ID`: Process only specific event ID
- `--dry-run`: Display data summary instead of creating Excel file
- `--log-level LEVEL`: Set logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)

## Troubleshooting

### Common Issues
1. **Login failures**: Check REQUESTRY_USERNAME and REQUESTRY_PASSWORD environment variables
2. **Parsing errors**: Use --log-level DEBUG to see detailed extraction information
3. **Performance issues**: Adjust --workers parameter based on system capabilities
4. **Data validation**: Use --dry-run to preview data before export

### Debugging Tips
- Use --dry-run with --log-level DEBUG for comprehensive troubleshooting
- Single event testing: --event-id for focused debugging
- Check network connectivity and server response times
- Monitor memory usage with high worker counts