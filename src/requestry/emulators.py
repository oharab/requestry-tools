"""Google Cloud Emulator configuration for offline development and debugging.

This module provides functionality to detect, configure, and manage Google Cloud
emulators for local development. It enables offline debugging by providing mock
implementations of cloud services.
"""

import os
import logging
import subprocess
import socket
from typing import Dict, Optional, Tuple, List
from pathlib import Path

logger = logging.getLogger(__name__)


class EmulatorManager:
    """Manages Google Cloud emulators for local development."""
    
    # Default emulator ports
    DEFAULT_PORTS = {
        'datastore': 8081,
        'firestore': 8080,
        'bigtable': 8086,
        'pubsub': 8085,
        'spanner': 9010,
        'cloud-sql-proxy': 3307,
    }
    
    def __init__(self):
        self.emulators = {}
        self.project_id = os.environ.get('GOOGLE_CLOUD_PROJECT', 'emulator-project')
        
    def is_emulator_mode(self) -> bool:
        """Check if application should run in emulator mode."""
        return (
            os.environ.get('USE_CLOUD_EMULATORS', '').lower() in ('true', '1', 'yes') or
            os.environ.get('REQUESTRY_EMULATOR_MODE', '').lower() in ('true', '1', 'yes') or
            self._detect_active_emulators()
        )
    
    def _detect_active_emulators(self) -> bool:
        """Detect if any Google Cloud emulators are currently running."""
        emulator_env_vars = [
            'DATASTORE_EMULATOR_HOST',
            'FIRESTORE_EMULATOR_HOST',
            'BIGTABLE_EMULATOR_HOST',
            'PUBSUB_EMULATOR_HOST',
            'SPANNER_EMULATOR_HOST',
        ]
        
        for env_var in emulator_env_vars:
            if os.environ.get(env_var):
                logger.debug(f"Detected active emulator: {env_var}={os.environ[env_var]}")
                return True
        
        return False
    
    def setup_emulator_environment(self) -> Dict[str, str]:
        """Configure environment variables for emulator usage."""
        env_updates = {}
        
        if self.is_emulator_mode():
            logger.info("Setting up emulator environment")
            
            # Set project ID for emulators
            env_updates['GOOGLE_CLOUD_PROJECT'] = self.project_id
            
            # Disable authentication for emulators
            env_updates['GOOGLE_APPLICATION_CREDENTIALS'] = ''
            env_updates['GCLOUD_PROJECT'] = self.project_id
            
            # Configure specific emulator hosts if not already set
            if not os.environ.get('DATASTORE_EMULATOR_HOST'):
                env_updates['DATASTORE_EMULATOR_HOST'] = f'localhost:{self.DEFAULT_PORTS["datastore"]}'
            
            if not os.environ.get('FIRESTORE_EMULATOR_HOST'):
                env_updates['FIRESTORE_EMULATOR_HOST'] = f'localhost:{self.DEFAULT_PORTS["firestore"]}'
            
            if not os.environ.get('PUBSUB_EMULATOR_HOST'):
                env_updates['PUBSUB_EMULATOR_HOST'] = f'localhost:{self.DEFAULT_PORTS["pubsub"]}'
            
            # Update current environment
            os.environ.update(env_updates)
            
            logger.info(f"Emulator environment configured for project: {self.project_id}")
        
        return env_updates
    
    def is_port_available(self, port: int) -> bool:
        """Check if a port is available for use."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            return sock.connect_ex(('localhost', port)) != 0
    
    def find_available_port(self, start_port: int = 8080) -> int:
        """Find the next available port starting from start_port."""
        port = start_port
        while not self.is_port_available(port):
            port += 1
            if port > 65535:
                raise RuntimeError("No available ports found")
        return port
    
    def get_emulator_endpoints(self) -> Dict[str, str]:
        """Get the endpoints for all configured emulators."""
        endpoints = {}
        
        for service, default_port in self.DEFAULT_PORTS.items():
            env_var = f'{service.upper().replace("-", "_")}_EMULATOR_HOST'
            endpoint = os.environ.get(env_var)
            if endpoint:
                endpoints[service] = endpoint
            elif self.is_emulator_mode():
                endpoints[service] = f'localhost:{default_port}'
        
        return endpoints


class MockGoogleSheetsEmulator:
    """Mock Google Sheets service for offline development."""
    
    def __init__(self, data_dir: Optional[str] = None):
        self.data_dir = Path(data_dir or './emulator_data/sheets')
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.spreadsheets = {}
        
    def create_spreadsheet(self, title: str) -> Dict:
        """Create a mock spreadsheet."""
        spreadsheet_id = f"mock_{title.replace(' ', '_').lower()}"
        spreadsheet_data = {
            'spreadsheetId': spreadsheet_id,
            'properties': {'title': title},
            'sheets': []
        }
        
        # Save to file
        import json
        file_path = self.data_dir / f"{spreadsheet_id}.json"
        with open(file_path, 'w') as f:
            json.dump(spreadsheet_data, f, indent=2)
        
        self.spreadsheets[spreadsheet_id] = spreadsheet_data
        logger.info(f"Mock spreadsheet created: {title} (ID: {spreadsheet_id})")
        return spreadsheet_data
    
    def add_worksheet(self, spreadsheet_id: str, title: str) -> Dict:
        """Add a worksheet to a mock spreadsheet."""
        if spreadsheet_id not in self.spreadsheets:
            # Load from file if exists
            self._load_spreadsheet(spreadsheet_id)
        
        worksheet_id = len(self.spreadsheets[spreadsheet_id]['sheets'])
        worksheet = {
            'properties': {
                'sheetId': worksheet_id,
                'title': title,
                'gridProperties': {'rowCount': 1000, 'columnCount': 26}
            }
        }
        
        self.spreadsheets[spreadsheet_id]['sheets'].append(worksheet)
        self._save_spreadsheet(spreadsheet_id)
        
        logger.info(f"Mock worksheet added: {title} to {spreadsheet_id}")
        return worksheet
    
    def update_values(self, spreadsheet_id: str, range_name: str, values: List[List]):
        """Update values in a mock spreadsheet."""
        if spreadsheet_id not in self.spreadsheets:
            self._load_spreadsheet(spreadsheet_id)
        
        # Save values to separate data file
        data_file = self.data_dir / f"{spreadsheet_id}_data.json"
        
        import json
        data = {}
        if data_file.exists():
            with open(data_file, 'r') as f:
                data = json.load(f)
        
        data[range_name] = values
        
        with open(data_file, 'w') as f:
            json.dump(data, f, indent=2)
        
        logger.info(f"Mock values updated: {range_name} in {spreadsheet_id} ({len(values)} rows)")
    
    def _load_spreadsheet(self, spreadsheet_id: str):
        """Load spreadsheet from file."""
        import json
        file_path = self.data_dir / f"{spreadsheet_id}.json"
        
        if file_path.exists():
            with open(file_path, 'r') as f:
                self.spreadsheets[spreadsheet_id] = json.load(f)
    
    def _save_spreadsheet(self, spreadsheet_id: str):
        """Save spreadsheet to file."""
        import json
        file_path = self.data_dir / f"{spreadsheet_id}.json"
        
        with open(file_path, 'w') as f:
            json.dump(self.spreadsheets[spreadsheet_id], f, indent=2)


def configure_emulator_logging():
    """Configure logging for emulator mode with local file output."""
    if not EmulatorManager().is_emulator_mode():
        return
    
    # Create logs directory
    log_dir = Path('./emulator_data/logs')
    log_dir.mkdir(parents=True, exist_ok=True)
    
    # Configure file handler for emulator logging
    import logging.handlers
    
    log_file = log_dir / 'requestry_emulator.log'
    file_handler = logging.handlers.RotatingFileHandler(
        log_file, maxBytes=10*1024*1024, backupCount=5
    )
    
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s'
    )
    file_handler.setFormatter(formatter)
    
    # Add to root logger
    root_logger = logging.getLogger()
    root_logger.addHandler(file_handler)
    root_logger.setLevel(logging.DEBUG)
    
    logger.info(f"Emulator logging configured: {log_file}")


def get_emulator_credentials() -> Tuple[Optional[object], str]:
    """Get mock credentials for emulator mode."""
    from unittest.mock import Mock
    
    # Create mock credentials
    mock_credentials = Mock()
    mock_credentials.token = "mock_token"
    mock_credentials.expiry = None
    mock_credentials.refresh = Mock()
    mock_credentials.apply = Mock()
    
    service_account_email = "emulator@mock-project.iam.gserviceaccount.com"
    
    logger.info("Using mock credentials for emulator mode")
    return mock_credentials, service_account_email


# Global emulator manager instance
emulator_manager = EmulatorManager()


def is_emulator_mode() -> bool:
    """Convenience function to check if running in emulator mode."""
    return emulator_manager.is_emulator_mode()


def setup_emulators():
    """Setup all emulators for local development."""
    if is_emulator_mode():
        logger.info("Initializing emulator mode")
        emulator_manager.setup_emulator_environment()
        configure_emulator_logging()
        
        # Create mock data directory
        Path('./emulator_data').mkdir(exist_ok=True)
        
        logger.info("Emulator mode initialized successfully")
        return True
    
    return False