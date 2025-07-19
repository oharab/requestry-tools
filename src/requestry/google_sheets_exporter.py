from __future__ import annotations

import os
from typing import TYPE_CHECKING

from loguru import logger

from .google_sheets_service import GoogleSheetsService

if TYPE_CHECKING:
    from .models import Event


def export_to_google_sheets(
    events: list[Event], 
    dry_run: bool = False, 
    spreadsheet_title: str = "Requestry_Data",
    credentials_path: str | None = None,
    folder_id: str | None = None,
    user_impersonate: str | None = None
) -> str | None:
    """
    Exports the scraped event data to Google Sheets.

    Args:
        events: A list of Event objects to export.
        dry_run: If True, the data will be displayed but not exported.
        spreadsheet_title: Base title for the Google Sheets document.
        credentials_path: Path to service account credentials JSON file.
        folder_id: Google Drive folder ID where the sheet should be created.
        user_impersonate: Email of user to impersonate when creating files.

    Returns:
        The URL of the created Google Sheets document, or None if dry_run is True.
    """
    if dry_run:
        logger.info("Dry run enabled. Displaying data summary instead of creating Google Sheets document.")
        _display_data_summary(events)
        return None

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
            credentials_path=credentials_path,
            folder_id=folder_id,
            user_impersonate=user_impersonate
        )

        # Create or update spreadsheet
        spreadsheet_url = sheets_service.create_or_update_spreadsheet(
            title=spreadsheet_title,
            events=events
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


def _display_data_summary(events: list[Event]) -> None:
    """
    Display a summary of the scraped data for dry-run mode.
    
    Args:
        events: A list of Event objects to summarize.
    """
    print("\n" + "="*80)
    print("📊 GOOGLE SHEETS EXPORT SUMMARY (DRY RUN)")
    print("="*80)
    
    if not events:
        print("❌ No events found to export.")
        return
    
    total_events = len(events)
    total_bookings = sum(len(event.bookings) for event in events)
    total_children = sum(len(booking.children) for event in events for booking in event.bookings)
    
    print(f"📈 OVERALL STATISTICS:")
    print(f"   • Total Events: {total_events}")
    print(f"   • Total Bookings: {total_bookings}")
    print(f"   • Total Children: {total_children}")
    print(f"   • Average Bookings per Event: {total_bookings / total_events:.1f}")
    if total_bookings > 0:
        print(f"   • Average Children per Booking: {total_children / total_bookings:.1f}")
    
    print(f"\n🗄️ GOOGLE SHEETS STRUCTURE:")
    print(f"   • Each event will be exported as a separate worksheet")
    print(f"   • Worksheet names will be based on event dates")
    print(f"   • A new version will be created with timestamp suffix")
    
    print(f"\n📋 EVENTS BREAKDOWN:")
    for i, event in enumerate(events, 1):
        event_bookings = len(event.bookings)
        event_children = sum(len(booking.children) for booking in event.bookings)
        
        print(f"   {i}. Event ID {event.event_id}: '{event.name or 'Unnamed Event'}'")
        print(f"      📅 Date: {event.date or 'Not specified'}")
        print(f"      🎫 Bookings: {event_bookings}")
        print(f"      👶 Children: {event_children}")
        
        if event.venue:
            print(f"      📍 Venue: {event.venue}")
        if event.start_time and event.end_time:
            print(f"      🕐 Time: {event.start_time} - {event.end_time}")
        
        # Show booking status breakdown
        if event.bookings:
            status_counts = {}
            for booking in event.bookings:
                status = booking.booking_status or "Unknown"
                status_counts[status] = status_counts.get(status, 0) + 1
            
            status_str = ", ".join([f"{status}: {count}" for status, count in status_counts.items()])
            print(f"      📊 Booking Status: {status_str}")
        
        # Show what the worksheet name will be
        if event.date:
            worksheet_name = event.date.replace("/", "-")
        else:
            worksheet_name = f"Event_{event.event_id}"
        print(f"      📝 Worksheet Name: {worksheet_name}")
        
        print()  # Empty line between events
    
    print(f"\n🔑 AUTHENTICATION:")
    credentials_path = os.getenv("GOOGLE_SHEETS_CREDENTIALS_PATH")
    if credentials_path:
        print(f"   • Credentials Path: {credentials_path}")
    else:
        print("   • Using default service account authentication")
    
    folder_id = os.getenv("GOOGLE_DRIVE_FOLDER_ID")
    if folder_id:
        print(f"   • Target Folder ID: {folder_id}")
    else:
        print("   • Will create in root Drive folder")
    
    print("="*80)
    print("💡 Use --log-level DEBUG for detailed parsing information")
    print("💡 Remove --dry-run to create the actual Google Sheets document")
    print("💡 Set GOOGLE_SHEETS_CREDENTIALS_PATH environment variable")
    print("💡 Set GOOGLE_DRIVE_FOLDER_ID to organize sheets in a specific folder")
    print("="*80)


def validate_google_sheets_config() -> None:
    """
    Validate Google Sheets configuration.
    
    Raises:
        ValueError: If required configuration is missing.
    """
    # Check for credentials
    credentials_path = os.getenv("GOOGLE_SHEETS_CREDENTIALS_PATH")
    if credentials_path and not os.path.exists(credentials_path):
        raise ValueError(f"Google Sheets credentials file not found: {credentials_path}")
    
    # If no credentials path is set, try to use default service account
    if not credentials_path:
        try:
            # Try to import gspread to check if default credentials are available
            import gspread
            # This will raise an exception if no default credentials are found
            gspread.service_account()
        except Exception as e:
            raise ValueError(
                "Google Sheets authentication not configured. "
                "Set GOOGLE_SHEETS_CREDENTIALS_PATH environment variable "
                f"or configure default service account. Error: {e}"
            )
    
    logger.info("Google Sheets configuration validated successfully")


def get_google_sheets_config_info() -> dict[str, str | None]:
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
    """Check if default service account credentials are available."""
    try:
        import gspread
        gspread.service_account()
        return True
    except Exception:
        return False