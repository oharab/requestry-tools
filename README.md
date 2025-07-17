# Requestry Scraper

A production-ready web scraper for the Requestry booking system.

## Features

- Robust HTML Parsing
- Session Management
- Data Integrity
- Error Recovery
- Clean Excel Output

## Installation

1.  Clone the repository:
    ```bash
    git clone <repository-url>
    cd requestry
    ```

2.  Create a virtual environment and install dependencies:
    ```bash
    uv venv
    source .venv/bin/activate
    uv pip install -e ".[test]"
    ```

3.  Set up your environment variables:
    -   Copy the `.env.example` file to `.env`:
        ```bash
        cp .env.example .env
        ```
    -   Open the `.env` file and add your credentials:
        ```
        REQUESTRY_USERNAME=your_username
        REQUESTRY_PASSWORD=your_password
        ```

## Usage

To run the scraper, use the `uv run` command:

```bash
uv run requestry
```

You can also pass arguments, like `--dry-run`:

```bash
uv run requestry -- --dry-run
```

The scraper will log its progress to the console and create a `scraper.log` file with detailed information. Once complete, the scraped data will be saved in a formatted Excel file named `requestry_bookings_{timestamp}.xlsx`.

## Running Tests

To run the unit tests, use `pytest`:

```bash
uv run pytest
```

## Dependencies

- httpx
- beautifulsoup4
- lxml
- openpyxl
- rich
- loguru
- pandas
- python-dotenv
- pytest
- pytest-mock