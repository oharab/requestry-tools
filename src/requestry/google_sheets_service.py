from __future__ import annotations

import time
from datetime import datetime
from typing import TYPE_CHECKING, Any

import gspread
import pandas as pd
import tenacity
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from loguru import logger

if TYPE_CHECKING:
    from .models import Event


# Google Sheets API rate limiting configuration
# Write requests per minute per user: 100 (we'll use 80 to be safe)
API_RATE_LIMIT_REQUESTS_PER_MINUTE = 80
API_RATE_LIMIT_DELAY = 60.0 / API_RATE_LIMIT_REQUESTS_PER_MINUTE  # ~0.75 seconds between requests

# Retry configuration for rate limit errors
def is_rate_limit_error(exception):
    """Check if the exception is a rate limit error."""
    if isinstance(exception, HttpError):
        return exception.resp.status == 429
    if isinstance(exception, gspread.exceptions.APIError):
        return "quota exceeded" in str(exception).lower() or "rate limit" in str(exception).lower()
    return False

def google_sheets_retry_decorator(func):
    """Decorator that adds rate limiting and retry logic to Google Sheets API calls."""
    @tenacity.retry(
        stop=tenacity.stop_after_attempt(5),
        wait=tenacity.wait_exponential(multiplier=2, min=4, max=60),
        retry=tenacity.retry_if_exception(is_rate_limit_error),
        before_sleep=tenacity.before_sleep_log(logger, "WARNING"),
        reraise=True
    )
    def wrapper(*args, **kwargs):
        # Add rate limiting delay
        time.sleep(API_RATE_LIMIT_DELAY)
        return func(*args, **kwargs)
    return wrapper


class GoogleSheetsService:
    """A service for managing Google Sheets operations."""

    def __init__(self, credentials_path: str | None = None, folder_id: str | None = None, user_impersonate: str | None = None) -> None:
        """
        Initialize the Google Sheets service.

        Args:
            credentials_path: Path to the service account JSON file. If None, uses default location.
            folder_id: Google Drive folder ID where sheets should be created.
            user_impersonate: Email of user to impersonate when creating files.
        """
        self.credentials_path = credentials_path
        self.folder_id = folder_id
        self.user_impersonate = user_impersonate
        self.client: gspread.Client | None = None
        self.drive_service = None
        self.credentials = None
        self._authenticate()

    def _authenticate(self) -> None:
        """Authenticate with Google Sheets API using service account with optional user impersonation."""
        try:
            if self.credentials_path:
                # Use custom credentials path
                logger.info(f"Authenticating with custom credentials: {self.credentials_path}")
                base_credentials = service_account.Credentials.from_service_account_file(
                    self.credentials_path,
                    scopes=[
                        'https://www.googleapis.com/auth/spreadsheets',
                        'https://www.googleapis.com/auth/drive'
                    ]
                )
                
                # Apply user impersonation if specified
                if self.user_impersonate:
                    logger.info(f"Impersonating user: {self.user_impersonate}")
                    self.credentials = base_credentials.with_subject(self.user_impersonate)
                    # Create gspread client with impersonated credentials
                    self.client = gspread.authorize(self.credentials)
                else:
                    self.credentials = base_credentials
                    self.client = gspread.service_account(filename=self.credentials_path)
            else:
                # Use default service account authentication
                logger.info("Authenticating with default service account")
                base_credentials = service_account.Credentials.from_service_account_info(
                    {},
                    scopes=[
                        'https://www.googleapis.com/auth/spreadsheets',
                        'https://www.googleapis.com/auth/drive'
                    ]
                )
                
                if self.user_impersonate:
                    logger.info(f"Impersonating user: {self.user_impersonate}")
                    self.credentials = base_credentials.with_subject(self.user_impersonate)
                    self.client = gspread.authorize(self.credentials)
                else:
                    self.credentials = base_credentials
                    self.client = gspread.service_account()
            
            # Initialize Drive API service for shared drive support
            self.drive_service = build('drive', 'v3', credentials=self.credentials)
            
            logger.info("Google Sheets authentication successful")
        except Exception as e:
            logger.error(f"Failed to authenticate with Google Sheets: {e}")
            raise

    def create_or_update_spreadsheet(self, title: str, events: list[Event], changes_df: pd.DataFrame | None = None, enable_diff_tracking: bool = True) -> str:
        """
        Create a new spreadsheet or update an existing one with versioning.

        Args:
            title: The base title for the spreadsheet.
            events: List of events to export.
            changes_df: DataFrame with changes to add as a separate sheet.
            enable_diff_tracking: Whether diff tracking is enabled.

        Returns:
            The URL of the created/updated spreadsheet.
        """
        if not self.client:
            raise RuntimeError("Google Sheets client not authenticated")

        try:
            # Check if a spreadsheet with the exact title already exists
            existing_sheets = self._find_existing_sheets(title)
            
            if existing_sheets:
                logger.info(f"Found existing spreadsheet with title '{title}'. Updating existing sheet.")
                # Use the existing sheet directly - this preserves version history
                spreadsheet = existing_sheets[0]
                
                # Load existing Changes sheet data BEFORE export (like Excel exporter does)
                existing_changes_data = self._load_existing_changes_data(spreadsheet)
            else:
                logger.info(f"Creating new spreadsheet: {title}")
                # Create completely new spreadsheet with base title
                spreadsheet = self._create_new_spreadsheet(title)
                existing_changes_data = None

            # Export data to the spreadsheet
            self._export_events_to_spreadsheet(spreadsheet, events)
            
            # Handle changes sheet - preserve historical data and add new changes
            self._handle_changes_sheet(spreadsheet, changes_df, enable_diff_tracking, existing_changes_data)
            
            logger.info(f"Successfully created/updated spreadsheet: {spreadsheet.url}")
            return spreadsheet.url

        except Exception as e:
            logger.error(f"Failed to create/update spreadsheet: {e}")
            raise

    def _find_existing_sheets(self, exact_title: str) -> list[gspread.Spreadsheet]:
        """Find existing spreadsheets with the exact title."""
        try:
            # Search for spreadsheets with the exact title
            all_sheets = self.client.list_spreadsheet_files()
            matching_sheets = []
            
            for sheet_info in all_sheets:
                if sheet_info['name'] == exact_title:
                    try:
                        sheet = self.client.open_by_key(sheet_info['id'])
                        matching_sheets.append(sheet)
                    except Exception as e:
                        logger.warning(f"Could not open sheet {sheet_info['name']}: {e}")
                        continue
            
            return matching_sheets
        except Exception as e:
            logger.error(f"Error finding existing sheets: {e}")
            return []

    def _create_new_version(self, base_title: str, template_sheet: gspread.Spreadsheet) -> gspread.Spreadsheet:
        """Create a new version based on an existing sheet."""
        try:
            # Find the next version number
            version_number = self._get_next_version_number(base_title)
            versioned_title = f"{base_title} v{version_number}"
            
            # Copy the existing sheet structure
            new_sheet = self.client.copy(template_sheet.id, title=versioned_title, copy_permissions=False)
            
            # If folder_id is specified, move the sheet to that folder
            if self.folder_id:
                self._move_to_folder(new_sheet, self.folder_id)
            
            logger.info(f"Created new version: {versioned_title}")
            return new_sheet
        except Exception as e:
            logger.error(f"Failed to create new version: {e}")
            # Fallback to creating a new sheet with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            fallback_title = f"{base_title}_{timestamp}"
            return self._create_new_spreadsheet(fallback_title)

    def _get_next_version_number(self, base_title: str) -> int:
        """Get the next version number for a spreadsheet."""
        try:
            all_sheets = self.client.list_spreadsheet_files()
            max_version = 1
            
            # Look for existing versions
            for sheet_info in all_sheets:
                name = sheet_info['name']
                if name.startswith(f"{base_title} v"):
                    try:
                        # Extract version number
                        version_part = name[len(f"{base_title} v"):]
                        version_num = int(version_part)
                        max_version = max(max_version, version_num + 1)
                    except (ValueError, IndexError):
                        continue
            
            return max_version
        except Exception as e:
            logger.warning(f"Could not determine version number: {e}")
            return 1

    def _create_new_spreadsheet(self, title: str) -> gspread.Spreadsheet:
        """Create a completely new spreadsheet with shared drive support."""
        try:
            if self.folder_id:
                # Check if this is a shared drive by trying to get drive info
                try:
                    drive_info = self.drive_service.drives().get(driveId=self.folder_id, fields='id,name').execute()
                    logger.info(f"Creating spreadsheet in shared drive: {drive_info.get('name', 'Unknown')}")
                    return self._create_in_shared_drive(title)
                except Exception:
                    # Not a shared drive, treat as regular folder
                    logger.info(f"Creating spreadsheet in regular folder: {self.folder_id}")
                    spreadsheet = self.client.create(title, folder_id=self.folder_id)
            else:
                spreadsheet = self.client.create(title)
            
            logger.info(f"Created new spreadsheet: {title}")
            return spreadsheet
        except Exception as e:
            logger.error(f"Failed to create new spreadsheet: {e}")
            raise

    def _create_in_shared_drive(self, title: str) -> gspread.Spreadsheet:
        """Create a new spreadsheet in a shared drive using Drive API."""
        try:
            # Create spreadsheet metadata
            file_metadata = {
                'name': title,
                'mimeType': 'application/vnd.google-apps.spreadsheet',
                'parents': [self.folder_id],
                'driveId': self.folder_id,
            }
            
            # Create the file in the shared drive
            file = self.drive_service.files().create(
                body=file_metadata,
                supportsTeamDrives=True,
                supportsAllDrives=True
            ).execute()
            
            # Open the created spreadsheet with gspread
            spreadsheet = self.client.open_by_key(file['id'])
            
            logger.info(f"Created spreadsheet in shared drive: {title} (ID: {file['id']})")
            return spreadsheet
            
        except Exception as e:
            logger.error(f"Failed to create spreadsheet in shared drive: {e}")
            # Fallback to regular creation
            return self.client.create(title)

    def _move_to_folder(self, spreadsheet: gspread.Spreadsheet, folder_id: str) -> None:
        """Move a spreadsheet to a specific folder."""
        try:
            # This requires the Google Drive API
            # For now, we'll log the intention but not implement the move
            logger.info(f"Would move spreadsheet to folder {folder_id} (requires Drive API)")
        except Exception as e:
            logger.warning(f"Could not move spreadsheet to folder: {e}")

    def _export_events_to_spreadsheet(self, spreadsheet: gspread.Spreadsheet, events: list[Event]) -> None:
        """Export events data to the spreadsheet."""
        logger.info(f"Exporting {len(events)} events to spreadsheet")
        
        # Clear existing worksheets except the first one and the Changes sheet
        worksheets = spreadsheet.worksheets()
        for worksheet in worksheets[1:]:
            # Don't delete the Changes sheet - preserve historical data
            if worksheet.title.lower() == 'changes':
                logger.info("Preserving existing Changes worksheet with historical data")
                continue
            try:
                spreadsheet.del_worksheet(worksheet)
            except Exception as e:
                logger.warning(f"Could not delete worksheet {worksheet.title}: {e}")

        # Export each event as a separate worksheet
        for i, event in enumerate(events):
            if not event.bookings:
                logger.warning(f"No bookings found for event {event.event_id}. Skipping.")
                continue

            # Create worksheet name
            if event.date:
                worksheet_name = event.date.replace("/", "-")
            else:
                worksheet_name = f"Event_{event.event_id}"
            
            # Ensure worksheet name is valid (max 100 chars, no special chars)
            worksheet_name = self._sanitize_worksheet_name(worksheet_name)

            try:
                if i == 0:
                    # Use the first worksheet
                    worksheet = spreadsheet.sheet1
                    worksheet.update_title(worksheet_name)
                else:
                    # Add new worksheet with rate limiting
                    worksheet = self._rate_limited_add_worksheet(spreadsheet, worksheet_name, 1000, 26)

                # Export event data to worksheet
                self._export_event_to_worksheet(worksheet, event)
                logger.info(f"Exported event {event.event_id} to worksheet '{worksheet_name}'")

            except Exception as e:
                logger.error(f"Failed to export event {event.event_id}: {e}")
                continue

    def _sanitize_worksheet_name(self, name: str) -> str:
        """Sanitize worksheet name to comply with Google Sheets requirements."""
        # Remove invalid characters
        invalid_chars = ['[', ']', '*', '?', ':', '\\', '/', "'"]
        for char in invalid_chars:
            name = name.replace(char, '-')
        
        # Limit length to 100 characters
        if len(name) > 100:
            name = name[:100]
        
        return name

    def _export_event_to_worksheet(self, worksheet: gspread.Worksheet, event: Event) -> None:
        """Export a single event's data to a worksheet."""
        # Prepare data rows
        rows = []
        
        # Create header row
        headers = [
            "Event_Date", "Event_ID", "Location", "Event_DateTime_Start", "Event_DateTime_End",
            "Booking_Status", "Booking_ID", "Customer_Name", "Ticket_Count", "Address",
            "Email", "Phone", "Booking_DateTime", "Paid_Status", "Child_Name", "Child_DoB",
            "Special_Requirements", "Check_In_Time"
        ]
        
        # Add dynamic columns for attendee data
        all_attendee_keys: set[str] = set()
        for booking in event.bookings:
            for child in booking.children:
                all_attendee_keys.update(child.attendee_data.keys())
        
        headers.extend(sorted(all_attendee_keys))
        rows.append(headers)

        # Add data rows
        for booking in event.bookings:
            for child in booking.children:
                # Format phone number as string to prevent conversion to number
                phone_formatted = f"'{booking.phone}" if booking.phone else ""
                
                row = [
                    event.date,
                    event.event_id,
                    event.location,
                    event.start_time.strftime("%H:%M:%S") if event.start_time else "",
                    event.end_time.strftime("%H:%M:%S") if event.end_time else "",
                    booking.booking_status,
                    booking.booking_id,
                    booking.customer_name,
                    booking.tickets,
                    booking.address,
                    booking.email,
                    phone_formatted,
                    booking.booking_date.strftime("%d/%m/%Y %H:%M:%S") if booking.booking_date else "",
                    booking.paid_status,
                    child.name,
                    child.date_of_birth.strftime("%d/%m/%Y") if child.date_of_birth else "",
                    child.special_requirements,
                    child.check_in_time,
                ]
                
                # Add attendee data columns with special formatting for phone numbers
                for key in sorted(all_attendee_keys):
                    value = child.attendee_data.get(key, "")
                    # Format emergency contact details as string to prevent phone number conversion
                    if key == "Emergency contact details (name and phone number)" and value:
                        value = f"'{value}"
                    row.append(value)
                
                rows.append(row)

        # Clear existing content and update with new data using rate-limited calls
        self._rate_limited_clear_worksheet(worksheet)
        if rows:
            self._rate_limited_update_worksheet(worksheet, rows)
            logger.info(f"Updated worksheet with {len(rows)} rows (including header)")

    def get_service_account_email(self) -> str:
        """Get the service account email for sharing purposes."""
        if not self.client:
            raise RuntimeError("Google Sheets client not authenticated")
        
        try:
            # Get the service account info
            service_account_info = self.client.auth.service_account_email
            return service_account_info
        except Exception as e:
            logger.error(f"Could not get service account email: {e}")
            return "unknown@serviceaccount.com"

    def find_existing_spreadsheet(self, base_title: str) -> dict[str, str] | None:
        """
        Find an existing spreadsheet by base title.
        
        Args:
            base_title: The base title to search for
            
        Returns:
            Dictionary with spreadsheet info or None if not found
        """
        try:
            existing_sheets = self._find_existing_sheets(base_title)
            if existing_sheets:
                sheet = existing_sheets[0]  # Get the first match
                return {
                    'id': sheet.id,
                    'name': sheet.title,
                    'url': sheet.url
                }
            return None
        except Exception as e:
            logger.error(f"Error finding existing spreadsheet: {e}")
            return None

    def download_spreadsheet_data(self, spreadsheet_id: str) -> list[dict[str, Any]] | None:
        """
        Download all data from a spreadsheet for comparison.
        
        Args:
            spreadsheet_id: The ID of the spreadsheet to download
            
        Returns:
            List of records as dictionaries, or None if error
        """
        try:
            spreadsheet = self.client.open_by_key(spreadsheet_id)
            all_records: list[dict[str, Any]] = []
            
            # Combine data from all worksheets except the Changes sheet
            for worksheet in spreadsheet.worksheets():
                if worksheet.title.lower() == 'changes':
                    continue  # Skip the changes sheet for comparison
                
                try:
                    records = worksheet.get_all_records()
                    all_records.extend(records)
                except Exception as e:
                    logger.warning(f"Could not read worksheet '{worksheet.title}': {e}")
                    continue
            
            logger.info(f"Downloaded {len(all_records)} records from spreadsheet for comparison")
            return all_records
            
        except Exception as e:
            logger.error(f"Error downloading spreadsheet data: {e}")
            return None

    def _load_existing_changes_data(self, spreadsheet: gspread.Spreadsheet) -> pd.DataFrame | None:
        """
        Load existing Changes sheet data from the spreadsheet before export starts.
        
        Args:
            spreadsheet: The spreadsheet to load Changes data from
            
        Returns:
            DataFrame with existing changes, or None if not found
        """
        try:
            changes_worksheet = spreadsheet.worksheet("Changes")
            existing_records = changes_worksheet.get_all_records()
            if existing_records:
                existing_changes_data = pd.DataFrame(existing_records)
                logger.info(f"Pre-loaded {len(existing_changes_data)} existing change records from Google Sheets")
                return existing_changes_data
        except gspread.WorksheetNotFound:
            logger.info("No existing Changes worksheet found in Google Sheets")
        except Exception as e:
            logger.warning(f"Could not load existing Changes worksheet: {e}")
        
        return None

    def _handle_changes_sheet(self, spreadsheet: gspread.Spreadsheet, changes_df: pd.DataFrame | None, enable_diff_tracking: bool, existing_changes_data: pd.DataFrame | None = None) -> None:
        """
        Handle the Changes sheet by preserving historical data and adding new changes.
        
        Args:
            spreadsheet: The spreadsheet to handle changes sheet for
            changes_df: DataFrame with new changes (if any)
            enable_diff_tracking: Whether diff tracking is enabled
            existing_changes_data: Pre-loaded existing changes data (if any)
        """
        from datetime import datetime
        
        # Use the pre-loaded existing changes data (more reliable than loading during export)
        
        # Prepare new changes data
        if changes_df is not None and not changes_df.empty:
            # We have new changes to add
            logger.info(f"Adding {len(changes_df)} new change records to Changes worksheet")
            new_changes_df = changes_df.copy()
        elif enable_diff_tracking:
            # No changes detected - add a "no changes" record
            logger.info("No changes detected - adding 'no changes' record to Changes worksheet")
            timestamp = datetime.now().isoformat()
            new_changes_df = pd.DataFrame([{
                'Timestamp': timestamp,
                'Change Type': 'NO_CHANGES',
                'Event ID': '',
                'Booking ID': '',
                'Child Name': '',
                'Record Type': '',
                'Field Name': '',
                'Old Value': '',
                'New Value': '',
            }])
        else:
            # Diff tracking is disabled
            new_changes_df = None
        
        # Combine existing and new changes
        if existing_changes_data is not None and new_changes_df is not None:
            # Append new changes to existing ones
            combined_changes_df = pd.concat([existing_changes_data, new_changes_df], ignore_index=True)
            logger.info(f"Combined Changes worksheet will have {len(combined_changes_df)} total records (preserving {len(existing_changes_data)} historical + {len(new_changes_df)} new)")
        elif new_changes_df is not None:
            # Only new changes (no existing worksheet)
            combined_changes_df = new_changes_df
            logger.info(f"Creating new Changes worksheet with {len(combined_changes_df)} records")
        elif existing_changes_data is not None:
            # Only existing changes (no new changes and diff tracking disabled)
            combined_changes_df = existing_changes_data
            logger.info(f"Preserving existing Changes worksheet with {len(combined_changes_df)} records")
        else:
            # No changes at all
            combined_changes_df = None
        
        # Write the changes worksheet if we have any data
        if combined_changes_df is not None:
            self._update_changes_sheet(spreadsheet, combined_changes_df)
            logger.info(f"Successfully updated Changes worksheet with {len(combined_changes_df)} records")

    def _update_changes_sheet(self, spreadsheet: gspread.Spreadsheet, changes_df: pd.DataFrame) -> None:
        """
        Update the Changes worksheet with the provided data (replaces existing content).
        
        Args:
            spreadsheet: The spreadsheet to update
            changes_df: DataFrame containing all changes data (historical + new)
        """
        try:
            # Try to find existing Changes worksheet
            changes_worksheet = None
            try:
                changes_worksheet = spreadsheet.worksheet("Changes")
                logger.info("Found existing Changes worksheet - updating")
            except gspread.WorksheetNotFound:
                # Create new Changes worksheet with rate limiting
                logger.info("Creating new Changes worksheet")
                changes_worksheet = self._rate_limited_add_worksheet(spreadsheet, "Changes", 1000, 20)

            # Convert DataFrame to list of lists for gspread
            if changes_df.empty:
                logger.warning("Changes DataFrame is empty - no data to export")
                return

            # Prepare data for Google Sheets
            headers = changes_df.columns.tolist()
            data_rows = changes_df.values.tolist()
            
            # Convert all values to strings to avoid type issues
            processed_rows = []
            for row in data_rows:
                processed_row = []
                for value in row:
                    if value is None or (isinstance(value, float) and pd.isna(value)):
                        processed_row.append("")
                    else:
                        processed_row.append(str(value))
                processed_rows.append(processed_row)
            
            # Combine headers and data
            all_rows = [headers] + processed_rows

            # Clear existing content and update with new data using rate-limited calls
            self._rate_limited_clear_worksheet(changes_worksheet)
            if all_rows:
                self._rate_limited_update_worksheet(changes_worksheet, all_rows)
                logger.info(f"Updated Changes worksheet with {len(data_rows)} change records (plus header)")

        except Exception as e:
            logger.error(f"Error updating changes sheet: {e}")
            raise

    def _add_changes_sheet(self, spreadsheet: gspread.Spreadsheet, changes_df: pd.DataFrame) -> None:
        """
        Add or update a Changes worksheet with diff tracking data.
        
        Args:
            spreadsheet: The spreadsheet to add the changes sheet to
            changes_df: DataFrame containing the changes data
        """
        try:
            # Try to find existing Changes worksheet
            changes_worksheet = None
            try:
                changes_worksheet = spreadsheet.worksheet("Changes")
                logger.info("Found existing Changes worksheet - updating")
            except gspread.WorksheetNotFound:
                # Create new Changes worksheet with rate limiting
                logger.info("Creating new Changes worksheet")
                changes_worksheet = self._rate_limited_add_worksheet(spreadsheet, "Changes", 1000, 20)

            # Convert DataFrame to list of lists for gspread
            if changes_df.empty:
                logger.warning("Changes DataFrame is empty - no data to export")
                return

            # Prepare data for upload
            headers = changes_df.columns.tolist()
            data_rows = []
            
            for _, row in changes_df.iterrows():
                # Convert all values to strings and handle NaN/None
                row_data = []
                for value in row:
                    if pd.isna(value) or value is None:
                        row_data.append("")
                    else:
                        row_data.append(str(value))
                data_rows.append(row_data)

            # Combine headers and data
            all_rows = [headers] + data_rows

            # Clear existing content and update with new data using rate-limited calls
            self._rate_limited_clear_worksheet(changes_worksheet)
            if all_rows:
                self._rate_limited_update_worksheet(changes_worksheet, all_rows)
                logger.info(f"Updated Changes worksheet with {len(data_rows)} change records (plus header)")

        except Exception as e:
            logger.error(f"Error adding changes sheet: {e}")
            raise

    @google_sheets_retry_decorator
    def _rate_limited_clear_worksheet(self, worksheet: gspread.Worksheet) -> None:
        """Clear a worksheet with rate limiting and retry logic."""
        logger.debug("Clearing worksheet with rate limiting")
        worksheet.clear()

    @google_sheets_retry_decorator  
    def _rate_limited_update_worksheet(self, worksheet: gspread.Worksheet, rows: list[list[Any]]) -> None:
        """Update a worksheet with rate limiting and retry logic."""
        logger.debug(f"Updating worksheet with {len(rows)} rows using rate limiting")
        
        # For large datasets, use batch updates to reduce API calls
        if len(rows) > 1000:
            logger.info("Large dataset detected - using batch updates")
            self._batch_update_worksheet(worksheet, rows)
        else:
            worksheet.update(rows, value_input_option='USER_ENTERED')

    def _batch_update_worksheet(self, worksheet: gspread.Worksheet, rows: list[list[Any]], batch_size: int = 1000) -> None:
        """Update worksheet in batches to reduce API calls."""
        total_rows = len(rows)
        logger.info(f"Batch updating {total_rows} rows in chunks of {batch_size}")
        
        for i in range(0, total_rows, batch_size):
            batch = rows[i:i + batch_size]
            start_row = i + 1
            end_row = min(i + batch_size, total_rows)
            
            logger.debug(f"Updating batch: rows {start_row} to {end_row}")
            
            # Calculate the range for this batch
            end_col = len(batch[0]) if batch else 1
            range_name = f"A{start_row}:{chr(ord('A') + end_col - 1)}{end_row}"
            
            # Use rate-limited update for each batch
            self._rate_limited_batch_update(worksheet, range_name, batch)

    @google_sheets_retry_decorator
    def _rate_limited_batch_update(self, worksheet: gspread.Worksheet, range_name: str, values: list[list[Any]]) -> None:
        """Perform a single batch update with rate limiting."""
        logger.debug(f"Batch updating range {range_name} with {len(values)} rows")
        worksheet.update(range_name, values, value_input_option='USER_ENTERED')

    @google_sheets_retry_decorator
    def _rate_limited_add_worksheet(self, spreadsheet: gspread.Spreadsheet, title: str, rows: int, cols: int) -> gspread.Worksheet:
        """Add a new worksheet with rate limiting and retry logic."""
        logger.debug(f"Adding worksheet '{title}' with rate limiting")
        return spreadsheet.add_worksheet(title=title, rows=rows, cols=cols)