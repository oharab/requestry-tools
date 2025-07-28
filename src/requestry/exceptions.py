"""Custom exceptions for the Requestry application."""

from __future__ import annotations


class RequestryError(Exception):
    """Base exception for all Requestry-related errors."""
    pass


class AuthenticationError(RequestryError):
    """Raised when authentication fails."""
    pass


class CSRFTokenError(AuthenticationError):
    """Raised when CSRF token cannot be extracted or is invalid."""
    pass


class ParsingError(RequestryError):
    """Base exception for parsing-related errors."""
    pass


class EventParsingError(ParsingError):
    """Raised when event parsing fails."""
    pass


class BookingParsingError(ParsingError):
    """Raised when booking parsing fails."""
    pass


class ChildParsingError(ParsingError):
    """Raised when child/attendee parsing fails."""
    pass


class ScrapingError(RequestryError):
    """Raised when scraping operations fail."""
    pass


class GoogleSheetsError(RequestryError):
    """Base exception for Google Sheets-related errors."""
    pass


class SheetsAuthenticationError(GoogleSheetsError):
    """Raised when Google Sheets authentication fails."""
    pass


class SheetsQuotaExceededError(GoogleSheetsError):
    """Raised when Google Sheets API quota is exceeded."""
    pass


class DiffTrackingError(RequestryError):
    """Raised when diff tracking operations fail."""
    pass


class ConfigurationError(RequestryError):
    """Raised when configuration is invalid or missing."""
    pass
