from __future__ import annotations

import os
from typing import Final

from dotenv import load_dotenv

load_dotenv()

def validate_config() -> None:
    """Validate required configuration at startup."""
    if not os.getenv("REQUESTRY_USERNAME"):
        raise ValueError("REQUESTRY_USERNAME environment variable is required")
    if not os.getenv("REQUESTRY_PASSWORD"):
        raise ValueError("REQUESTRY_PASSWORD environment variable is required")

# Scraper settings
REQUESTRY_USERNAME: Final[str] = os.getenv("REQUESTRY_USERNAME", "")
REQUESTRY_PASSWORD: Final[str] = os.getenv("REQUESTRY_PASSWORD", "")
BASE_URL: Final[str] = "https://requestryadmin.barnsley.gov.uk"
LOGIN_URL: Final[str] = f"{BASE_URL}/Identity/Account/Login"
EVENTS_URL: Final[str] = f"{BASE_URL}/Event"
EVENT_BOOKING_URL: Final[str] = f"{BASE_URL}/EventBooking/Index"
BOOKING_DETAILS_URL: Final[str] = f"{BASE_URL}/EventBooking/View"

# Excel export settings
EXCEL_FILENAME_PREFIX: Final[str] = "requestry_bookings"
EXCEL_FILE_EXTENSION: Final[str] = ".xlsx"

# Logging settings
LOG_FILE: Final[str] = "scraper.log"
LOG_LEVEL: Final[str] = "INFO"

# Rate limiting settings
REQUEST_DELAY_SECONDS: Final[int] = 2

# Google Sheets settings
GOOGLE_SHEETS_CREDENTIALS_PATH: Final[str] = os.getenv("GOOGLE_SHEETS_CREDENTIALS_PATH", "")
GOOGLE_DRIVE_FOLDER_ID: Final[str] = os.getenv("GOOGLE_DRIVE_FOLDER_ID", "")
GOOGLE_SHEETS_TITLE: Final[str] = os.getenv("GOOGLE_SHEETS_TITLE", "Requestry_Data")

# Diff tracking settings
ENABLE_DIFF_TRACKING: Final[bool] = os.getenv("ENABLE_DIFF_TRACKING", "true").lower() in ("true", "1", "yes")
ENABLE_FIELD_LEVEL_TRACKING: Final[bool] = os.getenv("ENABLE_FIELD_LEVEL_TRACKING", "true").lower() in ("true", "1", "yes")

# Caching settings
ENABLE_PARQUET_CACHE: Final[bool] = os.getenv("ENABLE_PARQUET_CACHE", "false").lower() in ("true", "1", "yes")
PARQUET_CACHE_FILE: Final[str] = os.getenv("PARQUET_CACHE_FILE", "requestry_cache.parquet")
