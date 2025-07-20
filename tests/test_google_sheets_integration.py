"""
Tests for Google Sheets diff tracking integration.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch
from datetime import date, datetime

import pandas as pd
import pytest

from requestry.google_sheets_exporter import (
    export_to_google_sheets,
    _perform_google_sheets_diff_tracking,
    _display_google_sheets_diff_summary
)
from requestry.google_sheets_service import GoogleSheetsService
from requestry.models import Booking, Child, Event


@pytest.fixture
def sample_events() -> list[Event]:
    """Create sample events for testing."""
    child1 = Child(
        name="Alice Smith",
        date_of_birth=date(2015, 5, 10),
        special_requirements="Vegetarian",
        attendee_data={"Emergency Contact": "Jane Smith"}
    )
    
    booking1 = Booking(
        booking_id=1001,
        customer_name="Jane Smith",
        tickets=2,
        email="jane@example.com",
        booking_status="Confirmed",
        children=[child1]
    )
    
    event = Event(
        event_id=101,
        name="Summer Camp 2024",
        date="01/07/2024",
        bookings=[booking1]
    )
    
    return [event]


class TestGoogleSheetsDiffIntegration:
    """Test Google Sheets diff tracking integration."""
    
    def test_export_function_signature(self, sample_events):
        """Test that the export function accepts diff tracking parameters."""
        # This should not raise any TypeError for missing parameters
        with patch('requestry.google_sheets_exporter.GoogleSheetsService') as mock_service_class:
            mock_service = MagicMock()
            mock_service.create_or_update_spreadsheet.return_value = "https://example.com/sheet"
            mock_service.get_service_account_email.return_value = "test@example.com"
            mock_service_class.return_value = mock_service
            
            # Call with all diff tracking parameters
            result = export_to_google_sheets(
                events=sample_events,
                dry_run=False,
                spreadsheet_title="Test_Sheet",
                enable_diff_tracking=True,
                enable_field_level_tracking=True
            )
            
            # Verify the service was called with the changes_df parameter
            mock_service.create_or_update_spreadsheet.assert_called_once()
            call_args = mock_service.create_or_update_spreadsheet.call_args
            assert 'changes_df' in call_args.kwargs or len(call_args.args) >= 3
            
            assert result == "https://example.com/sheet"
    
    def test_dry_run_with_diff_tracking(self, sample_events, capsys):
        """Test dry-run mode with diff tracking enabled."""
        with patch('requestry.google_sheets_exporter._display_google_sheets_diff_summary') as mock_diff_summary:
            result = export_to_google_sheets(
                events=sample_events,
                dry_run=True,
                spreadsheet_title="Test_Sheet",
                enable_diff_tracking=True,
                enable_field_level_tracking=True
            )
            
            # Should return None for dry run
            assert result is None
            
            # Should call diff summary
            mock_diff_summary.assert_called_once()
    
    def test_diff_tracking_disabled(self, sample_events):
        """Test that diff tracking can be disabled."""
        with patch('requestry.google_sheets_exporter.GoogleSheetsService') as mock_service_class:
            mock_service = MagicMock()
            mock_service.create_or_update_spreadsheet.return_value = "https://example.com/sheet"
            mock_service.get_service_account_email.return_value = "test@example.com"
            mock_service_class.return_value = mock_service
            
            with patch('requestry.google_sheets_exporter._perform_google_sheets_diff_tracking') as mock_diff:
                result = export_to_google_sheets(
                    events=sample_events,
                    dry_run=False,
                    spreadsheet_title="Test_Sheet",
                    enable_diff_tracking=False,  # Disabled
                    enable_field_level_tracking=False
                )
                
                # Diff tracking should not be called
                mock_diff.assert_not_called()
                
                # Service should be called with None for changes_df
                mock_service.create_or_update_spreadsheet.assert_called_once()
                call_args = mock_service.create_or_update_spreadsheet.call_args
                # changes_df should be None or not provided
                if 'changes_df' in call_args.kwargs:
                    assert call_args.kwargs['changes_df'] is None
                
                assert result == "https://example.com/sheet"

    def test_perform_diff_tracking_no_previous_data(self, sample_events):
        """Test diff tracking when no previous data exists."""
        mock_service = MagicMock()
        mock_service.find_existing_spreadsheet.return_value = None
        
        result = _perform_google_sheets_diff_tracking(
            events=sample_events,
            spreadsheet_title="Test_Sheet",
            sheets_service=mock_service,
            enable_field_level_tracking=True
        )
        
        assert result is None
        mock_service.find_existing_spreadsheet.assert_called_once_with("Test_Sheet")

    def test_perform_diff_tracking_with_previous_data(self, sample_events):
        """Test diff tracking with previous data."""
        mock_service = MagicMock()
        mock_service.find_existing_spreadsheet.return_value = {
            'id': 'test_sheet_id',
            'name': 'Test_Sheet',
            'url': 'https://example.com/sheet'
        }
        
        # Mock previous data
        previous_data = [
            {
                'Event ID': 101,
                'Booking ID': 1001,
                'Customer Name': 'Jane Smith',
                'Child Name': 'Alice Smith',
                'Special Requirements': 'None',  # Different from current
                'Email': 'jane@example.com'
            }
        ]
        mock_service.download_spreadsheet_data.return_value = previous_data
        
        with patch('tempfile.NamedTemporaryFile') as mock_temp_file:
            with patch('pathlib.Path') as mock_path:
                # Setup mock temporary file
                mock_file = MagicMock()
                mock_file.name = '/tmp/test.xlsx'
                mock_temp_file.return_value.__enter__.return_value = mock_file
                
                mock_temp_path = MagicMock()
                mock_temp_path.unlink = MagicMock()
                mock_path.return_value = mock_temp_path
                
                with patch('pandas.DataFrame.to_excel') as mock_to_excel:
                    with patch('requestry.google_sheets_exporter.DataDiffTracker') as mock_diff_tracker_class:
                        # Setup mock diff tracker
                        mock_diff_tracker = MagicMock()
                        mock_changes = [MagicMock()]  # Mock change records
                        mock_diff_tracker.compare_extracts.return_value = mock_changes
                        
                        # Mock DataFrame creation
                        mock_changes_df = pd.DataFrame([{
                            'Change Type': 'UPDATE',
                            'Event ID': 101,
                            'Booking ID': 1001,
                            'Field Name': 'Special Requirements',
                            'Old Value': 'None',
                            'New Value': 'Vegetarian'
                        }])
                        mock_diff_tracker.export_changes_to_dataframe.return_value = mock_changes_df
                        mock_diff_tracker_class.return_value = mock_diff_tracker
                        
                        result = _perform_google_sheets_diff_tracking(
                            events=sample_events,
                            spreadsheet_title="Test_Sheet",
                            sheets_service=mock_service,
                            enable_field_level_tracking=True
                        )
                        
                        # Should return the changes DataFrame
                        assert result is not None
                        assert len(result) == 1
                        assert result.iloc[0]['Change Type'] == 'UPDATE'
                        
                        # Verify calls
                        mock_service.find_existing_spreadsheet.assert_called_once()
                        mock_service.download_spreadsheet_data.assert_called_once()
                        mock_diff_tracker.compare_extracts.assert_called_once()

    def test_display_diff_summary(self, sample_events, capsys):
        """Test the diff summary display function."""
        with patch('requestry.google_sheets_exporter.GoogleSheetsService') as mock_service_class:
            mock_service = MagicMock()
            mock_service.find_existing_spreadsheet.return_value = {
                'id': 'test_id',
                'name': 'Test_Sheet',
                'url': 'https://example.com'
            }
            mock_service_class.return_value = mock_service
            
            with patch('requestry.google_sheets_exporter._perform_google_sheets_diff_tracking') as mock_diff:
                # Mock changes DataFrame
                changes_df = pd.DataFrame([{
                    'Change Type': 'UPDATE',
                    'Event ID': 101,
                    'Booking ID': 1001,
                    'Child Name': 'Alice Smith',
                    'Field Name': 'Special Requirements',
                    'Old Value': 'None',
                    'New Value': 'Vegetarian'
                }])
                mock_diff.return_value = changes_df
                
                _display_google_sheets_diff_summary(
                    events=sample_events,
                    spreadsheet_title="Test_Sheet",
                    credentials_path=None,
                    folder_id=None,
                    user_impersonate=None,
                    enable_field_level_tracking=True
                )
                
                # Check that output was printed
                captured = capsys.readouterr()
                assert "GOOGLE SHEETS DIFF TRACKING SUMMARY" in captured.out
                assert "UPDATE: 1 records" in captured.out
                assert "Special Requirements" in captured.out


class TestGoogleSheetsServiceMethods:
    """Test new methods added to GoogleSheetsService."""
    
    def test_find_existing_spreadsheet(self):
        """Test finding existing spreadsheet."""
        with patch('requestry.google_sheets_service.GoogleSheetsService._authenticate'):
            # Mock existing sheet
            mock_sheet = MagicMock()
            mock_sheet.id = 'test_id'
            mock_sheet.title = 'Test_Sheet'
            mock_sheet.url = 'https://example.com'
            
            service = GoogleSheetsService()
            service._find_existing_sheets = MagicMock(return_value=[mock_sheet])
            
            result = service.find_existing_spreadsheet('Test_Sheet')
            
            assert result is not None
            assert result['id'] == 'test_id'
            assert result['name'] == 'Test_Sheet'
            assert result['url'] == 'https://example.com'

    def test_find_existing_spreadsheet_not_found(self):
        """Test finding non-existent spreadsheet."""
        with patch('requestry.google_sheets_service.GoogleSheetsService._authenticate'):
            service = GoogleSheetsService()
            service._find_existing_sheets = MagicMock(return_value=[])
            
            result = service.find_existing_spreadsheet('Nonexistent_Sheet')
            
            assert result is None