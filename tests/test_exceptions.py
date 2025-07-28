"""Tests for custom exceptions."""

import pytest

from requestry.exceptions import (
    AuthenticationError,
    BookingParsingError,
    CSRFTokenError,
    ChildParsingError,
    ConfigurationError,
    DiffTrackingError,
    EventParsingError,
    GoogleSheetsError,
    ParsingError,
    RequestryError,
    ScrapingError,
    SheetsAuthenticationError,
    SheetsQuotaExceededError,
)


class TestExceptionHierarchy:
    """Tests for exception hierarchy and inheritance."""
    
    def test_base_exception(self):
        """Test base RequestryError exception."""
        error = RequestryError("Base error")
        assert str(error) == "Base error"
        assert isinstance(error, Exception)
    
    def test_authentication_errors(self):
        """Test authentication-related exceptions."""
        auth_error = AuthenticationError("Auth failed")
        csrf_error = CSRFTokenError("CSRF token missing")
        
        assert isinstance(auth_error, RequestryError)
        assert isinstance(csrf_error, AuthenticationError)
        assert isinstance(csrf_error, RequestryError)
    
    def test_parsing_errors(self):
        """Test parsing-related exceptions."""
        base_parsing = ParsingError("Parsing failed")
        event_parsing = EventParsingError("Event parsing failed")
        booking_parsing = BookingParsingError("Booking parsing failed")
        child_parsing = ChildParsingError("Child parsing failed")
        
        assert isinstance(base_parsing, RequestryError)
        assert isinstance(event_parsing, ParsingError)
        assert isinstance(booking_parsing, ParsingError)
        assert isinstance(child_parsing, ParsingError)
        
        # All should inherit from RequestryError
        assert isinstance(event_parsing, RequestryError)
        assert isinstance(booking_parsing, RequestryError)
        assert isinstance(child_parsing, RequestryError)
    
    def test_google_sheets_errors(self):
        """Test Google Sheets-related exceptions."""
        base_sheets = GoogleSheetsError("Sheets error")
        auth_sheets = SheetsAuthenticationError("Sheets auth failed")
        quota_sheets = SheetsQuotaExceededError("Quota exceeded")
        
        assert isinstance(base_sheets, RequestryError)
        assert isinstance(auth_sheets, GoogleSheetsError)
        assert isinstance(quota_sheets, GoogleSheetsError)
        
        # All should inherit from RequestryError
        assert isinstance(auth_sheets, RequestryError)
        assert isinstance(quota_sheets, RequestryError)
    
    def test_other_errors(self):
        """Test other specific exceptions."""
        scraping_error = ScrapingError("Scraping failed")
        diff_error = DiffTrackingError("Diff tracking failed")
        config_error = ConfigurationError("Config invalid")
        
        assert isinstance(scraping_error, RequestryError)
        assert isinstance(diff_error, RequestryError)
        assert isinstance(config_error, RequestryError)
    
    def test_exception_chaining(self):
        """Test exception chaining with custom exceptions."""
        original_error = ValueError("Original error")
        
        try:
            raise original_error
        except ValueError as e:
            chained_error = EventParsingError("Event parsing failed")
            chained_error.__cause__ = e
            
        assert isinstance(chained_error, EventParsingError)
        assert isinstance(chained_error, ParsingError)
        assert isinstance(chained_error, RequestryError)
        assert chained_error.__cause__ is original_error
    
    def test_exception_messages(self):
        """Test that exception messages are preserved."""
        test_message = "This is a test error message"
        
        errors = [
            RequestryError(test_message),
            AuthenticationError(test_message),
            CSRFTokenError(test_message),
            ParsingError(test_message),
            EventParsingError(test_message),
            BookingParsingError(test_message),
            ChildParsingError(test_message),
            ScrapingError(test_message),
            GoogleSheetsError(test_message),
            SheetsAuthenticationError(test_message),
            SheetsQuotaExceededError(test_message),
            DiffTrackingError(test_message),
            ConfigurationError(test_message),
        ]
        
        for error in errors:
            assert str(error) == test_message
    
    def test_raise_and_catch_specific_exceptions(self):
        """Test raising and catching specific exception types."""
        # Test catching specific exception
        with pytest.raises(EventParsingError):
            raise EventParsingError("Event error")
        
        # Test catching parent exception
        with pytest.raises(ParsingError):
            raise EventParsingError("Event error")
        
        # Test catching base exception
        with pytest.raises(RequestryError):
            raise EventParsingError("Event error")
        
        # Test catching built-in Exception
        with pytest.raises(Exception):
            raise EventParsingError("Event error")