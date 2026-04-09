"""
Integration tests for Google Cloud emulator functionality.

These tests verify that the emulator system works correctly and can be used
for offline development and debugging.
"""

import os
import tempfile
import pytest
from pathlib import Path
from unittest.mock import patch

# Add src to path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from requestry.emulators import (
    EmulatorManager, 
    MockGoogleSheetsEmulator, 
    is_emulator_mode, 
    setup_emulators,
    get_emulator_credentials
)
from requestry.cloud_auth import get_google_credentials
from requestry.utils import configure_logger
from requestry.mock_sheets_service import MockGoogleSheetsService


class TestEmulatorManager:
    """Test the EmulatorManager class."""
    
    def test_emulator_mode_detection_via_environment_variable(self):
        """Test emulator mode detection via USE_CLOUD_EMULATORS."""
        with patch.dict(os.environ, {"USE_CLOUD_EMULATORS": "true"}):
            manager = EmulatorManager()
            assert manager.is_emulator_mode() is True
        
        with patch.dict(os.environ, {"USE_CLOUD_EMULATORS": "false"}):
            manager = EmulatorManager()
            assert manager.is_emulator_mode() is False
    
    def test_emulator_mode_detection_via_requestry_flag(self):
        """Test emulator mode detection via REQUESTRY_EMULATOR_MODE."""
        with patch.dict(os.environ, {"REQUESTRY_EMULATOR_MODE": "1"}):
            manager = EmulatorManager()
            assert manager.is_emulator_mode() is True
    
    def test_emulator_mode_detection_via_active_emulators(self):
        """Test emulator mode detection via active emulator environment variables."""
        with patch.dict(os.environ, {"DATASTORE_EMULATOR_HOST": "localhost:8081"}):
            manager = EmulatorManager()
            assert manager.is_emulator_mode() is True
    
    def test_emulator_environment_setup(self):
        """Test that emulator environment is set up correctly."""
        with patch.dict(os.environ, {"USE_CLOUD_EMULATORS": "true"}):
            manager = EmulatorManager()
            env_updates = manager.setup_emulator_environment()
            
            assert env_updates["GOOGLE_CLOUD_PROJECT"] == "emulator-project"
            assert env_updates["GOOGLE_APPLICATION_CREDENTIALS"] == ""
            assert "DATASTORE_EMULATOR_HOST" in env_updates
            assert "FIRESTORE_EMULATOR_HOST" in env_updates
    
    def test_port_availability_check(self):
        """Test port availability checking."""
        manager = EmulatorManager()
        
        # Test with a port that should be available
        assert manager.is_port_available(65000) is True
        
        # Test finding an available port
        available_port = manager.find_available_port(8080)
        assert available_port >= 8080
        assert manager.is_port_available(available_port) is True


class TestMockGoogleSheetsEmulator:
    """Test the MockGoogleSheetsEmulator class."""
    
    def test_mock_sheets_emulator_initialization(self):
        """Test mock sheets emulator initializes correctly."""
        with tempfile.TemporaryDirectory() as temp_dir:
            emulator = MockGoogleSheetsEmulator(data_dir=temp_dir)
            
            assert emulator.data_dir == Path(temp_dir)
            assert emulator.data_dir.exists()
            assert isinstance(emulator.spreadsheets, dict)
    
    def test_create_spreadsheet(self):
        """Test creating a mock spreadsheet."""
        with tempfile.TemporaryDirectory() as temp_dir:
            emulator = MockGoogleSheetsEmulator(data_dir=temp_dir)
            
            spreadsheet = emulator.create_spreadsheet("Test Spreadsheet")
            
            assert "mock_test_spreadsheet" in spreadsheet["spreadsheetId"]
            assert spreadsheet["properties"]["title"] == "Test Spreadsheet"
            assert len(spreadsheet["sheets"]) == 1
            
            # Verify file was created
            metadata_file = Path(temp_dir) / f"{spreadsheet['spreadsheetId']}.json"
            assert metadata_file.exists()
    
    def test_add_worksheet(self):
        """Test adding a worksheet to a mock spreadsheet."""
        with tempfile.TemporaryDirectory() as temp_dir:
            emulator = MockGoogleSheetsEmulator(data_dir=temp_dir)
            
            # Create spreadsheet first
            spreadsheet = emulator.create_spreadsheet("Test Spreadsheet")
            spreadsheet_id = spreadsheet["spreadsheetId"]
            
            # Add worksheet
            worksheet = emulator.add_worksheet(spreadsheet_id, "New Sheet")
            
            assert worksheet["properties"]["title"] == "New Sheet"
            assert worksheet["properties"]["sheetId"] == 1
    
    def test_update_values(self):
        """Test updating values in a mock spreadsheet."""
        with tempfile.TemporaryDirectory() as temp_dir:
            emulator = MockGoogleSheetsEmulator(data_dir=temp_dir)
            
            # Create spreadsheet
            spreadsheet = emulator.create_spreadsheet("Test Spreadsheet")
            spreadsheet_id = spreadsheet["spreadsheetId"]
            
            # Update values
            test_values = [["Header1", "Header2"], ["Data1", "Data2"]]
            emulator.update_values(spreadsheet_id, "Sheet1!A1:B2", test_values)
            
            # Verify data file was created
            data_file = Path(temp_dir) / f"{spreadsheet_id}_data.json"
            assert data_file.exists()


class TestMockGoogleSheetsService:
    """Test the MockGoogleSheetsService class."""
    
    def test_mock_sheets_service_initialization(self):
        """Test mock sheets service initializes correctly."""
        with tempfile.TemporaryDirectory() as temp_dir:
            service = MockGoogleSheetsService(data_dir=temp_dir)
            
            assert service.data_dir == Path(temp_dir)
            assert service.user_impersonate == "mock-user@example.com"
            assert service.drive_folder_id == "mock-folder-id"
    
    def test_create_or_update_spreadsheet(self):
        """Test creating/updating a spreadsheet."""
        with tempfile.TemporaryDirectory() as temp_dir:
            service = MockGoogleSheetsService(data_dir=temp_dir)
            
            # Test data
            test_data = [
                {"Event ID": "123", "Event Name": "Test Event"},
                {"Event ID": "124", "Event Name": "Another Event"}
            ]
            
            result = service.create_or_update_spreadsheet("Test Export", test_data)
            
            assert "mock_test_export" in result["id"]
            assert result["name"] == "Test Export"
            assert result["url"].startswith("https://docs.google.com/spreadsheets/d/")
    
    def test_find_existing_spreadsheet(self):
        """Test finding existing spreadsheets."""
        with tempfile.TemporaryDirectory() as temp_dir:
            service = MockGoogleSheetsService(data_dir=temp_dir)
            
            # Create a spreadsheet first
            test_data = [{"Event ID": "123"}]
            created = service.create_or_update_spreadsheet("Existing Sheet", test_data)
            
            # Try to find it
            found = service.find_existing_spreadsheet("Existing Sheet")
            
            assert found is not None
            assert found["id"] == created["id"]
            assert found["name"] == created["name"]
    
    def test_read_existing_spreadsheet_data(self):
        """Test reading data from existing spreadsheets."""
        with tempfile.TemporaryDirectory() as temp_dir:
            service = MockGoogleSheetsService(data_dir=temp_dir)
            
            # Create spreadsheet with data
            test_data = [
                {"Event ID": "123", "Event Name": "Test Event"},
                {"Event ID": "124", "Event Name": "Another Event"}
            ]
            created = service.create_or_update_spreadsheet("Data Test", test_data)
            
            # Read the data back
            data = service.read_existing_spreadsheet_data(created["id"])
            
            assert "Event_Bookings" in data
            assert len(data["Event_Bookings"]) == 2  # Two data rows


class TestEmulatorIntegration:
    """Test integration between emulator components."""
    
    def test_emulator_mode_function(self):
        """Test the is_emulator_mode() convenience function."""
        with patch.dict(os.environ, {"USE_CLOUD_EMULATORS": "true"}):
            assert is_emulator_mode() is True
        
        with patch.dict(os.environ, {}, clear=True):
            assert is_emulator_mode() is False
    
    def test_setup_emulators_function(self):
        """Test the setup_emulators() function."""
        with patch.dict(os.environ, {"USE_CLOUD_EMULATORS": "true"}):
            # Mock the configure_emulator_logging to avoid file system operations
            with patch('requestry.emulators.configure_emulator_logging'):
                result = setup_emulators()
                assert result is True
                
                # Check that environment was set up
                assert os.environ.get("GOOGLE_CLOUD_PROJECT") == "emulator-project"
    
    def test_get_emulator_credentials(self):
        """Test getting mock credentials for emulator mode."""
        credentials, email = get_emulator_credentials()
        
        assert credentials is not None
        assert hasattr(credentials, 'token')
        assert email == "emulator@mock-project.iam.gserviceaccount.com"
    
    def test_authentication_with_emulator_mode(self):
        """Test that authentication uses emulator credentials when in emulator mode."""
        with patch.dict(os.environ, {"USE_CLOUD_EMULATORS": "true"}):
            credentials, email = get_google_credentials()
            
            assert credentials is not None
            assert email == "emulator@mock-project.iam.gserviceaccount.com"
    
    def test_logging_configuration_with_emulator_mode(self):
        """Test that logging is configured correctly in emulator mode."""
        with patch.dict(os.environ, {"USE_CLOUD_EMULATORS": "true"}):
            # Mock the actual logging setup to avoid file system operations
            with patch('requestry.emulators.configure_emulator_logging') as mock_config:
                configure_logger("DEBUG")
                mock_config.assert_called_once()


class TestEmulatorEnvironmentVariables:
    """Test environment variable handling for emulators."""
    
    def test_emulator_environment_variables_precedence(self):
        """Test precedence of different emulator environment variables."""
        # Test USE_CLOUD_EMULATORS takes precedence
        with patch.dict(os.environ, {
            "USE_CLOUD_EMULATORS": "true",
            "REQUESTRY_EMULATOR_MODE": "false"
        }):
            assert is_emulator_mode() is True
        
        # Test REQUESTRY_EMULATOR_MODE when USE_CLOUD_EMULATORS is not set
        with patch.dict(os.environ, {
            "REQUESTRY_EMULATOR_MODE": "true"
        }, clear=True):
            assert is_emulator_mode() is True
        
        # Test active emulator detection
        with patch.dict(os.environ, {
            "DATASTORE_EMULATOR_HOST": "localhost:8081"
        }, clear=True):
            assert is_emulator_mode() is True
    
    def test_emulator_endpoints_configuration(self):
        """Test that emulator endpoints are configured correctly."""
        with patch.dict(os.environ, {"USE_CLOUD_EMULATORS": "true"}):
            manager = EmulatorManager()
            endpoints = manager.get_emulator_endpoints()
            
            assert "datastore" in endpoints
            assert "firestore" in endpoints
            assert "pubsub" in endpoints
            
            # Check that endpoints have correct format
            for service, endpoint in endpoints.items():
                assert "localhost:" in endpoint


# Pytest fixtures and configuration
@pytest.fixture
def temp_emulator_dir():
    """Provide a temporary directory for emulator data."""
    with tempfile.TemporaryDirectory() as temp_dir:
        yield temp_dir


@pytest.fixture
def mock_emulator_environment():
    """Set up emulator environment variables for testing."""
    with patch.dict(os.environ, {
        "USE_CLOUD_EMULATORS": "true",
        "GOOGLE_CLOUD_PROJECT": "test-emulator-project",
        "DATASTORE_EMULATOR_HOST": "localhost:8081",
        "FIRESTORE_EMULATOR_HOST": "localhost:8080"
    }):
        yield


def test_emulator_integration_with_fixtures(mock_emulator_environment, temp_emulator_dir):
    """Test emulator integration using fixtures."""
    # This test demonstrates how to use the fixtures
    assert is_emulator_mode() is True
    assert os.environ.get("GOOGLE_CLOUD_PROJECT") == "test-emulator-project"
    
    # Test creating mock service with temporary directory
    service = MockGoogleSheetsService(data_dir=temp_emulator_dir)
    assert service.data_dir == Path(temp_emulator_dir)


if __name__ == "__main__":
    # Run tests if executed directly
    pytest.main([__file__, "-v"])