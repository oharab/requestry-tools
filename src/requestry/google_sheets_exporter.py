from __future__ import annotations

import os
import logging
from typing import TYPE_CHECKING

import pandas as pd

from .diff_tracker import DataDiffTracker
from .google_sheets_service import GoogleSheetsService

if TYPE_CHECKING:
    from .models import Event

# Get logger for this module
logger = logging.getLogger(__name__)


def export_to_google_sheets(
    events: list[Event], 
    spreadsheet_title: str = "Requestry_Data",
    credentials_path: str | None = None,
    folder_id: str | None = None,
    user_impersonate: str | None = None,
    enable_diff_tracking: bool = True,
    enable_field_level_tracking: bool = True
) -> str | None:
    """
    Exports the scraped event data to Google Sheets with optional diff tracking.

    Args:
        events: A list of Event objects to export.
        spreadsheet_title: Base title for the Google Sheets document.
        credentials_path: Path to service account credentials JSON file.
        folder_id: Google Drive folder ID where the sheet should be created.
        user_impersonate: Email of user to impersonate when creating files.
        enable_diff_tracking: If True, compare with previous data and track changes.
        enable_field_level_tracking: If True, track field-level changes.

    Returns:
        The URL of the created Google Sheets document.
    """

    if not events:
        logger.warning("No events to export to Google Sheets.")
        return None

    # Get credentials path from environment if not provided
    if not credentials_path:
        credentials_path = os.getenv("GOOGLE_SHEETS_CREDENTIALS_PATH")
    
    # Get folder ID from environment if not provided
    if not folder_id:
        folder_id = os.getenv("GOOGLE_DRIVE_FOLDER_ID")
    
    # Get user impersonation from environment if not provided
    if not user_impersonate:
        user_impersonate = os.getenv("GOOGLE_USER_IMPERSONATE")

    try:
        # Initialize Google Sheets service
        sheets_service = GoogleSheetsService(
            folder_id=folder_id,
            user_impersonate=user_impersonate,
            credentials_path=credentials_path
        )

        # Handle diff tracking if enabled
        changes_df = None
        if enable_diff_tracking:
            changes_df = _perform_google_sheets_diff_tracking(
                events, spreadsheet_title, sheets_service, enable_field_level_tracking
            )

        # Create or update spreadsheet
        spreadsheet_url = sheets_service.create_or_update_spreadsheet(
            title=spreadsheet_title,
            events=events,
            changes_df=changes_df,
            enable_diff_tracking=enable_diff_tracking
        )

        logger.info(f"Successfully exported data to Google Sheets: {spreadsheet_url}")
        
        # Log sharing information
        service_account_email = sheets_service.get_service_account_email()
        logger.info(f"Note: The spreadsheet is accessible by the service account: {service_account_email}")
        logger.info("Share the spreadsheet with specific users or make it public as needed.")
        
        return spreadsheet_url

    except Exception as e:
        logger.error(f"Failed to export data to Google Sheets: {e}")
        logger.error("Make sure you have:")
        logger.error("1. Set up a Google Cloud project with Sheets API enabled")
        logger.error("2. Created a service account with appropriate permissions")
        logger.error("3. Downloaded the service account JSON credentials")
        logger.error("4. Set the GOOGLE_SHEETS_CREDENTIALS_PATH environment variable")
        logger.error("5. Shared the target folder with the service account email")
        raise




def validate_google_sheets_config() -> None:
    """
    Validate Google Sheets configuration using the new cloud authentication system.
    
    Raises:
        ValueError: If required configuration is missing.
    """
    import os
    from .cloud_auth import get_google_credentials
    
    try:
        # Get user impersonation setting from environment
        user_impersonate = os.getenv("GOOGLE_USER_IMPERSONATE")
        
        # Use the new cloud authentication system to validate credentials with impersonation
        _, service_account_email = get_google_credentials(user_impersonate=user_impersonate)
        
        if user_impersonate:
            logger.info(f"Google Sheets configuration validated successfully with impersonation: {user_impersonate} (service account: {service_account_email})")
        else:
            logger.info(f"Google Sheets configuration validated successfully using service account: {service_account_email}")
    except Exception as e:
        raise ValueError(
            "Google Sheets authentication not configured. "
            "Ensure service account is properly configured for Cloud Run with domain-wide delegation "
            f"and GOOGLE_USER_IMPERSONATE is set if needed. Error: {e}"
        )


def get_google_sheets_config_info() -> dict[str, str | bool | None]:
    """
    Get current Google Sheets configuration information.
    
    Returns:
        Dictionary with configuration details.
    """
    return {
        "credentials_path": os.getenv("GOOGLE_SHEETS_CREDENTIALS_PATH"),
        "folder_id": os.getenv("GOOGLE_DRIVE_FOLDER_ID"),
        "has_default_credentials": _has_default_credentials(),
    }


def _has_default_credentials() -> bool:
    """Check if service account credentials are available using cloud authentication with impersonation."""
    try:
        import os
        from .cloud_auth import get_google_credentials
        user_impersonate = os.getenv("GOOGLE_USER_IMPERSONATE")
        get_google_credentials(user_impersonate=user_impersonate)
        return True
    except Exception:
        return False


def _perform_google_sheets_diff_tracking(
    events: list[Event], 
    spreadsheet_title: str, 
    sheets_service: GoogleSheetsService,
    enable_field_level_tracking: bool
) -> pd.DataFrame | None:
    """
    Perform diff tracking by comparing current events with previous Google Sheets data.
    
    Args:
        events: Current events data
        spreadsheet_title: Title of the spreadsheet to compare against
        sheets_service: Google Sheets service instance
        enable_field_level_tracking: Whether to track field-level changes
        
    Returns:
        DataFrame with changes if any found, None otherwise
    """
    try:
        # Find existing spreadsheet
        existing_spreadsheet = sheets_service.find_existing_spreadsheet(spreadsheet_title)
        if not existing_spreadsheet:
            logger.info("No previous Google Sheets data found - all records will be treated as new")
            return None
        
        logger.info(f"Comparing with previous Google Sheets data from: {existing_spreadsheet['name']}")
        
        # Download previous data
        previous_data = sheets_service.download_spreadsheet_data(existing_spreadsheet['id'])
        if not previous_data:
            logger.info("No data found in previous spreadsheet")
            return None
        
        # Initialize diff tracker
        diff_tracker = DataDiffTracker(enable_field_level_tracking=enable_field_level_tracking)
        
        # Create a temporary DataFrame from previous data for comparison
        import tempfile
        from pathlib import Path
        
        with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as temp_file:
            temp_path = Path(temp_file.name)
            
            # Convert previous data to Excel format for comparison
            previous_df = pd.DataFrame(previous_data)
            previous_df.to_excel(temp_path, index=False)
            
            # Compare extracts
            changes = diff_tracker.compare_extracts(events, temp_path)
            
            # Clean up temp file
            temp_path.unlink()
            
            if not changes:
                logger.info("No differences detected between current and previous Google Sheets data")
                return None
            
            # Convert changes to DataFrame
            changes_df = diff_tracker.export_changes_to_dataframe(changes)
            logger.info(f"Detected {len(changes)} total changes")
            
            return changes_df
        
    except Exception as e:
        logger.error(f"Error during Google Sheets diff tracking: {e}")
        logger.debug("Continuing without diff tracking")
        return None


