# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Requestry is a Python library for extracting and parsing event booking data from HTML pages. It provides robust data extraction capabilities for event management systems, focusing on scraping event information, bookings, and attendee details.

## Core Architecture

### Data Models (models.py)
- **Event**: Represents events with id, name, date/time, venue, and associated bookings
- **Booking**: Represents individual bookings with customer info, payment status, and children
- **Child**: Represents attendee details with personal info and medical requirements

### Parser System (parser.py)
The parser module contains the core HTML parsing logic:
- `parse_events()`: Extracts events from listing pages with generator pattern
- `parse_event_details()`: Enriches events with venue and timing details
- `parse_bookings()`: Parses bookings by status (Confirmed, Pending, Cancelled, Waiting List)
- `parse_booking_details()`: Extracts detailed booking and child information
- Uses BeautifulSoup for HTML parsing with specific CSS selectors and table structures

### Service Layer (services.py, scraper.py)
- **ScraperService**: Handles HTTP requests and session management
- **run_scraper()**: Orchestrates the complete scraping workflow
- Implements pagination handling for large event lists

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

# Run scraper for all events
uv run requestry

# Run scraper for specific event ID (useful for testing)
uv run requestry --event-id 48139

# Run with dry-run mode (show data summary instead of creating Excel file)
uv run requestry --dry-run

# Run with debug logging
uv run requestry --log-level DEBUG
```

## Key Technical Details

### Date/Time Parsing
The parser handles complex date formats like "Monday, 28 July 2025\n09:30 to 13:30" and converts them to Python date/time objects using custom parsing logic with month name mapping.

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
- Configurable output with dry-run mode for testing

## Dependencies
- **beautifulsoup4 + lxml**: HTML parsing
- **loguru**: Logging throughout the application
- **httpx**: HTTP client for web requests
- **pandas + openpyxl**: Excel export functionality
- **pytest + pytest-cov**: Testing framework