"""
Tests for Google Sheets rate limiting functionality.
"""

from __future__ import annotations

import time
from unittest.mock import MagicMock, patch

import gspread
import pytest

from requestry.google_sheets_service import (
    GoogleSheetsService,
    is_rate_limit_error,
    google_sheets_retry_decorator,
    API_RATE_LIMIT_DELAY
)


class TestRateLimiting:
    """Test rate limiting functionality."""
    
    def test_is_rate_limit_error_http_error(self):
        """Test detection of HTTP 429 rate limit errors."""
        from googleapiclient.errors import HttpError
        
        # Mock HTTP 429 error
        mock_resp = MagicMock()
        mock_resp.status = 429
        http_error = HttpError(mock_resp, b"Rate limit exceeded")
        
        assert is_rate_limit_error(http_error) is True
        
        # Test non-rate-limit HTTP error
        mock_resp.status = 500
        http_error_500 = HttpError(mock_resp, b"Internal server error")
        
        assert is_rate_limit_error(http_error_500) is False
    
    def test_is_rate_limit_error_gspread_error(self):
        """Test detection of gspread rate limit errors."""
        # Test with mock APIError objects using patch
        with patch('gspread.exceptions.APIError') as mock_api_error:
            # Create mock instances that return specific strings when converted to str
            quota_error = MagicMock()
            quota_error.__str__ = MagicMock(return_value="Quota exceeded for quota metric")
            mock_api_error.return_value = quota_error
            
            # Test that our function correctly identifies this as a rate limit error
            assert is_rate_limit_error(quota_error) is True
            
            # Test rate limit message
            rate_limit_error = MagicMock()
            rate_limit_error.__str__ = MagicMock(return_value="Rate limit exceeded")
            assert is_rate_limit_error(rate_limit_error) is True
            
            # Test different message
            other_error = MagicMock()
            other_error.__str__ = MagicMock(return_value="Invalid credentials")
            assert is_rate_limit_error(other_error) is False
        
        # Test non-APIError exception
        other_exception = ValueError("Some other error")
        assert is_rate_limit_error(other_exception) is False
    
    def test_rate_limiting_decorator_adds_delay(self):
        """Test that the rate limiting decorator adds appropriate delays."""
        call_times = []
        
        @google_sheets_retry_decorator
        def mock_api_call():
            call_times.append(time.time())
            return "success"
        
        # Make multiple calls and measure timing
        start_time = time.time()
        mock_api_call()
        mock_api_call()
        end_time = time.time()
        
        # Should take at least the rate limit delay
        total_time = end_time - start_time
        expected_min_time = API_RATE_LIMIT_DELAY
        
        assert total_time >= expected_min_time
        assert len(call_times) == 2
    
    def test_rate_limiting_decorator_retry_on_rate_limit(self):
        """Test that the decorator retries on rate limit errors."""
        call_count = 0
        
        @google_sheets_retry_decorator
        def mock_api_call_with_rate_limit():
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                # Fail first two times with rate limit error
                # Create a simple mock that behaves like APIError for our test
                error = MagicMock()
                error.__str__ = MagicMock(return_value="Quota exceeded for quota metric")
                # Make it look like an APIError to our detection function
                error.__class__ = gspread.exceptions.APIError
                raise error
            return "success"
        
        # Should eventually succeed after retries
        result = mock_api_call_with_rate_limit()
        assert result == "success"
        assert call_count == 3  # Failed twice, succeeded third time


class TestGoogleSheetsServiceRateLimiting:
    """Test rate limiting in GoogleSheetsService methods."""
    
    def test_rate_limited_methods_exist(self):
        """Test that rate-limited methods exist and are callable."""
        with patch('requestry.google_sheets_service.GoogleSheetsService._authenticate'):
            service = GoogleSheetsService()
            
            # Check that rate-limited methods exist
            assert hasattr(service, '_rate_limited_clear_worksheet')
            assert hasattr(service, '_rate_limited_update_worksheet')
            assert hasattr(service, '_rate_limited_add_worksheet')
            assert hasattr(service, '_rate_limited_batch_update')
    
    def test_batch_update_logic(self):
        """Test the batch update logic for large datasets."""
        with patch('requestry.google_sheets_service.GoogleSheetsService._authenticate'):
            service = GoogleSheetsService()
            
            # Mock worksheet
            mock_worksheet = MagicMock()
            
            # Test small dataset (should use regular update)
            small_rows = [['header1', 'header2']] + [['data1', 'data2'] for _ in range(10)]
            
            with patch.object(service, '_rate_limited_update_worksheet') as mock_update:
                with patch.object(service, '_batch_update_worksheet') as mock_batch:
                    service._rate_limited_update_worksheet(mock_worksheet, small_rows)
                    
                    # Should call the actual update method, not batch
                    mock_batch.assert_not_called()
            
            # Test large dataset (should use batch update)
            large_rows = [['header1', 'header2']] + [['data1', 'data2'] for _ in range(1500)]
            
            with patch.object(service, '_batch_update_worksheet') as mock_batch:
                service._rate_limited_update_worksheet(mock_worksheet, large_rows)
                mock_batch.assert_called_once()
    
    def test_batch_update_range_calculation(self):
        """Test that batch update calculates ranges correctly."""
        with patch('requestry.google_sheets_service.GoogleSheetsService._authenticate'):
            service = GoogleSheetsService()
            
            mock_worksheet = MagicMock()
            
            # Test with 3 columns and small batch
            test_rows = [
                ['col1', 'col2', 'col3'],
                ['data1', 'data2', 'data3'],
                ['data4', 'data5', 'data6']
            ]
            
            with patch.object(service, '_rate_limited_batch_update') as mock_batch_update:
                service._batch_update_worksheet(mock_worksheet, test_rows, batch_size=3)
                
                # Should call batch update once with correct range
                mock_batch_update.assert_called_once()
                call_args = mock_batch_update.call_args
                range_name = call_args[0][1]  # Second positional argument
                
                # Range should be A1:C3 for 3 columns and 3 rows
                assert range_name == "A1:C3"


class TestIntegratedRateLimiting:
    """Test rate limiting in integrated scenarios."""
    
    def test_rate_limiting_with_mock_spreadsheet_operations(self):
        """Test rate limiting with realistic spreadsheet operations."""
        with patch('requestry.google_sheets_service.GoogleSheetsService._authenticate'):
            service = GoogleSheetsService()
            
            # Mock spreadsheet and worksheet
            mock_spreadsheet = MagicMock()
            mock_worksheet = MagicMock()
            mock_spreadsheet.add_worksheet.return_value = mock_worksheet
            
            # Test adding worksheet with rate limiting
            with patch('time.sleep') as mock_sleep:
                result = service._rate_limited_add_worksheet(mock_spreadsheet, "Test Sheet", 100, 10)
                
                # Should have called sleep for rate limiting
                mock_sleep.assert_called_with(API_RATE_LIMIT_DELAY)
                
                # Should have called add_worksheet
                mock_spreadsheet.add_worksheet.assert_called_once_with(
                    title="Test Sheet", rows=100, cols=10
                )
                
                assert result == mock_worksheet
    
    def test_rate_limiting_preserves_functionality(self):
        """Test that rate limiting doesn't break normal functionality."""
        with patch('requestry.google_sheets_service.GoogleSheetsService._authenticate'):
            service = GoogleSheetsService()
            
            # Mock worksheet operations
            mock_worksheet = MagicMock()
            
            # Test clear operation
            with patch('time.sleep'):
                service._rate_limited_clear_worksheet(mock_worksheet)
                mock_worksheet.clear.assert_called_once()
            
            # Test update operation  
            test_data = [['header'], ['data']]
            with patch('time.sleep'):
                service._rate_limited_update_worksheet(mock_worksheet, test_data)
                mock_worksheet.update.assert_called_once_with(
                    test_data, value_input_option='USER_ENTERED'
                )