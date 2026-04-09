"""Mock Google Sheets service for offline development and testing.

This module provides a mock implementation of the Google Sheets service that can be used
for offline debugging and development without requiring actual Google Cloud credentials
or internet connectivity.
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional
from unittest.mock import Mock

logger = logging.getLogger(__name__)


class MockGoogleSheetsService:
    """Mock implementation of GoogleSheetsService for offline development."""
    
    def __init__(self, data_dir: Optional[str] = None):
        """
        Initialize the mock Google Sheets service.
        
        Args:
            data_dir: Directory to store mock spreadsheet data
        """
        self.data_dir = Path(data_dir or './emulator_data/sheets')
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        # Mock properties to match the real service
        self.user_impersonate = "mock-user@example.com"
        self.drive_folder_id = "mock-folder-id"
        self.credentials_path = None
        self.cloud_project = "mock-project"
        
        # Storage for mock spreadsheets
        self.spreadsheets = {}
        self.worksheets = {}
        
        logger.info(f"Mock Google Sheets service initialized with data directory: {self.data_dir}")
    
    def find_existing_spreadsheet(self, base_title: str) -> Optional[Dict]:
        """
        Find existing spreadsheet by title pattern.
        
        Args:
            base_title: Base title to search for
            
        Returns:
            Dictionary with spreadsheet info or None if not found
        """
        logger.info(f"Searching for existing spreadsheet with base title: {base_title}")
        
        # Look for existing spreadsheet files
        for file_path in self.data_dir.glob(f"*{base_title.replace(' ', '_').lower()}*.json"):
            try:
                with open(file_path, 'r') as f:
                    spreadsheet_data = json.load(f)
                
                spreadsheet_info = {
                    'id': spreadsheet_data['spreadsheetId'],
                    'name': spreadsheet_data['properties']['title'],
                    'url': f"https://docs.google.com/spreadsheets/d/{spreadsheet_data['spreadsheetId']}/edit"
                }
                
                logger.info(f"Found existing mock spreadsheet: {spreadsheet_info['name']} (ID: {spreadsheet_info['id']})")
                return spreadsheet_info
                
            except (json.JSONDecodeError, KeyError, IOError) as e:
                logger.warning(f"Failed to load spreadsheet from {file_path}: {e}")
        
        logger.info("No existing spreadsheet found")
        return None
    
    def create_or_update_spreadsheet(self, title: str, event_data: List[Dict], 
                                   changes_data: Optional[List[Dict]] = None) -> Dict:
        """
        Create a new spreadsheet or update existing one.
        
        Args:
            title: Title for the spreadsheet
            event_data: List of event/booking data
            changes_data: Optional list of change records
            
        Returns:
            Dictionary with spreadsheet info
        """
        logger.info(f"Creating/updating mock spreadsheet: {title}")
        
        # Generate mock spreadsheet ID
        spreadsheet_id = f"mock_{title.replace(' ', '_').lower()}_{len(self.spreadsheets)}"
        
        # Create spreadsheet structure
        spreadsheet_data = {
            'spreadsheetId': spreadsheet_id,
            'properties': {'title': title},
            'sheets': []
        }
        
        # Add main data sheet
        main_sheet = {
            'properties': {
                'sheetId': 0,
                'title': 'Event_Bookings',
                'gridProperties': {'rowCount': len(event_data) + 10, 'columnCount': 50}
            }
        }
        spreadsheet_data['sheets'].append(main_sheet)
        
        # Add changes sheet if provided
        if changes_data:
            changes_sheet = {
                'properties': {
                    'sheetId': 1,
                    'title': 'Changes',
                    'gridProperties': {'rowCount': len(changes_data) + 10, 'columnCount': 20}
                }
            }
            spreadsheet_data['sheets'].append(changes_sheet)
        
        # Save spreadsheet metadata
        metadata_file = self.data_dir / f"{spreadsheet_id}.json"
        with open(metadata_file, 'w') as f:
            json.dump(spreadsheet_data, f, indent=2)
        
        # Save data separately
        self._save_sheet_data(spreadsheet_id, 'Event_Bookings', event_data)
        if changes_data:
            self._save_sheet_data(spreadsheet_id, 'Changes', changes_data)
        
        self.spreadsheets[spreadsheet_id] = spreadsheet_data
        
        spreadsheet_info = {
            'id': spreadsheet_id,
            'name': title,
            'url': f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit"
        }
        
        logger.info(f"Mock spreadsheet created/updated successfully: {title}")
        logger.info(f"Data saved to: {metadata_file}")
        
        return spreadsheet_info
    
    def read_existing_spreadsheet_data(self, spreadsheet_id: str) -> Dict[str, List[List]]:
        """
        Read data from all sheets in an existing spreadsheet.
        
        Args:
            spreadsheet_id: ID of the spreadsheet to read
            
        Returns:
            Dictionary mapping sheet names to their data
        """
        logger.info(f"Reading data from mock spreadsheet: {spreadsheet_id}")
        
        all_data = {}
        
        # Load spreadsheet metadata
        metadata_file = self.data_dir / f"{spreadsheet_id}.json"
        if not metadata_file.exists():
            logger.warning(f"Spreadsheet metadata not found: {metadata_file}")
            return all_data
        
        try:
            with open(metadata_file, 'r') as f:
                spreadsheet_data = json.load(f)
            
            # Read data from each sheet
            for sheet in spreadsheet_data.get('sheets', []):
                sheet_name = sheet['properties']['title']
                
                # Skip reading Changes sheet for comparison purposes
                if sheet_name.lower() in ['changes', 'change']:
                    logger.debug(f"Skipping Changes sheet: {sheet_name}")
                    continue
                
                sheet_data = self._load_sheet_data(spreadsheet_id, sheet_name)
                if sheet_data:
                    all_data[sheet_name] = sheet_data
                    logger.debug(f"Loaded {len(sheet_data)} rows from sheet: {sheet_name}")
            
            logger.info(f"Successfully read data from {len(all_data)} sheets")
            
        except (json.JSONDecodeError, IOError) as e:
            logger.error(f"Failed to read spreadsheet data: {e}")
        
        return all_data
    
    def read_changes_sheet_data(self, spreadsheet_id: str) -> List[Dict]:
        """
        Read existing changes data from the Changes sheet.
        
        Args:
            spreadsheet_id: ID of the spreadsheet
            
        Returns:
            List of change records
        """
        logger.info(f"Reading changes data from mock spreadsheet: {spreadsheet_id}")
        
        changes_data = self._load_sheet_data(spreadsheet_id, 'Changes')
        if not changes_data:
            logger.info("No existing changes data found")
            return []
        
        # Convert raw data to change records
        if len(changes_data) < 2:  # Need at least header and one data row
            logger.info("Changes sheet has no data rows")
            return []
        
        headers = changes_data[0]
        change_records = []
        
        for row in changes_data[1:]:
            if len(row) >= len(headers):
                record = dict(zip(headers, row))
                change_records.append(record)
        
        logger.info(f"Loaded {len(change_records)} existing change records")
        return change_records
    
    def _save_sheet_data(self, spreadsheet_id: str, sheet_name: str, data: List[Any]):
        """Save data for a specific sheet."""
        data_file = self.data_dir / f"{spreadsheet_id}_{sheet_name}.json"
        
        # Convert data to JSON-serializable format
        serializable_data = []
        for row in data:
            if isinstance(row, dict):
                # Convert dict to list of values
                serializable_data.append(list(row.values()))
            elif isinstance(row, list):
                serializable_data.append(row)
            else:
                serializable_data.append([str(row)])
        
        with open(data_file, 'w') as f:
            json.dump(serializable_data, f, indent=2, default=str)
        
        logger.debug(f"Saved {len(serializable_data)} rows to {data_file}")
    
    def _load_sheet_data(self, spreadsheet_id: str, sheet_name: str) -> List[List]:
        """Load data for a specific sheet."""
        data_file = self.data_dir / f"{spreadsheet_id}_{sheet_name}.json"
        
        if not data_file.exists():
            logger.debug(f"Sheet data file not found: {data_file}")
            return []
        
        try:
            with open(data_file, 'r') as f:
                data = json.load(f)
            
            logger.debug(f"Loaded {len(data)} rows from {data_file}")
            return data
            
        except (json.JSONDecodeError, IOError) as e:
            logger.warning(f"Failed to load sheet data from {data_file}: {e}")
            return []
    
    def cleanup_old_files(self, base_title: str, keep_count: int = 5):
        """
        Clean up old mock spreadsheet files.
        
        Args:
            base_title: Base title pattern to match
            keep_count: Number of recent files to keep
        """
        logger.info(f"Cleaning up old mock files for: {base_title}")
        
        pattern = f"*{base_title.replace(' ', '_').lower()}*"
        files = list(self.data_dir.glob(pattern))
        
        if len(files) <= keep_count:
            logger.info(f"Only {len(files)} files found, no cleanup needed")
            return
        
        # Sort by modification time and remove oldest files
        files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
        files_to_remove = files[keep_count:]
        
        for file_path in files_to_remove:
            try:
                file_path.unlink()
                logger.debug(f"Removed old mock file: {file_path}")
            except OSError as e:
                logger.warning(f"Failed to remove file {file_path}: {e}")
        
        logger.info(f"Cleaned up {len(files_to_remove)} old mock files")


def create_mock_gspread_client():
    """Create a mock gspread client for testing purposes."""
    mock_client = Mock()
    
    # Mock spreadsheet object
    mock_spreadsheet = Mock()
    mock_spreadsheet.id = "mock_spreadsheet_id"
    mock_spreadsheet.title = "Mock Spreadsheet"
    mock_spreadsheet.url = "https://docs.google.com/spreadsheets/d/mock_spreadsheet_id/edit"
    
    # Mock worksheet object
    mock_worksheet = Mock()
    mock_worksheet.title = "Mock Worksheet"
    mock_worksheet.id = 0
    mock_worksheet.row_count = 1000
    mock_worksheet.col_count = 26
    
    # Mock methods
    mock_worksheet.get_all_values.return_value = [["Header1", "Header2"], ["Data1", "Data2"]]
    mock_worksheet.update.return_value = {"updatedCells": 2}
    mock_worksheet.clear.return_value = {"clearedRange": "A1:Z1000"}
    
    mock_spreadsheet.worksheets.return_value = [mock_worksheet]
    mock_spreadsheet.worksheet.return_value = mock_worksheet
    mock_spreadsheet.add_worksheet.return_value = mock_worksheet
    
    mock_client.create.return_value = mock_spreadsheet
    mock_client.open.return_value = mock_spreadsheet
    mock_client.open_by_key.return_value = mock_spreadsheet
    
    logger.info("Created mock gspread client for testing")
    return mock_client


def create_mock_drive_service():
    """Create a mock Google Drive service for testing purposes."""
    mock_service = Mock()
    
    # Mock file operations
    mock_file = {
        'id': 'mock_file_id',
        'name': 'Mock Spreadsheet',
        'webViewLink': 'https://docs.google.com/spreadsheets/d/mock_file_id/edit'
    }
    
    mock_service.files().create().execute.return_value = mock_file
    mock_service.files().get().execute.return_value = mock_file
    mock_service.files().list().execute.return_value = {'files': [mock_file]}
    
    # Mock permissions
    mock_permission = {'id': 'mock_permission_id'}
    mock_service.permissions().create().execute.return_value = mock_permission
    
    logger.info("Created mock Drive service for testing")
    return mock_service