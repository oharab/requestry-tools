# Requestry - Event Booking Data Extraction

A Python library for extracting and parsing event booking data from HTML pages. This project provides robust data extraction capabilities for event management systems.

## Features

- **Event Parsing**: Extract event information from listing pages
- **Booking Parsing**: Parse booking details by status (Confirmed, Pending, Cancelled, Waiting List)
- **Child Data Extraction**: Comprehensive child attendee information parsing
- **Data Type Conversion**: Automatic conversion of dates and times to Python objects
- **Error Handling**: Robust error handling for malformed HTML
- **Type Safety**: Full type annotations throughout the codebase

## Project Structure

```
requestry/
├── src/requestry/
│   ├── __init__.py
│   ├── models.py          # Data models (Event, Booking, Child)
│   ├── parser.py          # HTML parsing logic
│   ├── app.py             # Application entry point
│   ├── config.py          # Configuration management
│   ├── excel_exporter.py  # Excel export functionality
│   ├── scraper.py         # Web scraping utilities
│   ├── services.py        # Business logic services
│   └── utils.py           # Utility functions
├── tests/
│   ├── __init__.py
│   └── test_parser.py     # Comprehensive test suite
├── pyproject.toml         # Project configuration
└── README.md             # This file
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
# Run scraper for all events
uv run requestry

# Run scraper for a specific event ID only
uv run requestry --event-id 48139

# Run with dry-run mode (show data summary instead of creating Excel file)
uv run requestry --dry-run

# Run with debug logging
uv run requestry --log-level DEBUG

# Combine options
uv run requestry --event-id 48139 --dry-run --log-level DEBUG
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
    start_time: time | None = None
    end_time: time | None = None
    venue: str | None = None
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

## Development

### Code Style

The project follows Python best practices:
- Type annotations for all functions and classes
- Comprehensive docstrings following PEP 257
- Error handling with proper logging
- Modular design with clear separation of concerns

### Adding New Features

1. Create feature branch
2. Add tests first (TDD approach)
3. Implement functionality
4. Ensure all tests pass
5. Update documentation

### Dependencies

- **beautifulsoup4**: HTML parsing
- **lxml**: XML/HTML parser backend
- **loguru**: Logging
- **pytest**: Testing framework
- **pytest-cov**: Coverage reporting

## License

[Add your license information here]

## Contributing

[Add contribution guidelines here]