from __future__ import annotations

import os
from datetime import datetime
from typing import TYPE_CHECKING, Any

import gspread
from google.oauth2 import service_account
from googleapiclient.discovery import build
from loguru import logger

if TYPE_CHECKING:
    from .models import Event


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

    def create_or_update_spreadsheet(self, title: str, events: list[Event]) -> str:
        """
        Create a new spreadsheet or update an existing one with versioning.

        Args:
            title: The base title for the spreadsheet.
            events: List of events to export.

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
            else:
                logger.info(f"Creating new spreadsheet: {title}")
                # Create completely new spreadsheet with base title
                spreadsheet = self._create_new_spreadsheet(title)

            # Export data to the spreadsheet
            self._export_events_to_spreadsheet(spreadsheet, events)
            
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
        
        # Clear existing worksheets except the first one
        worksheets = spreadsheet.worksheets()
        for worksheet in worksheets[1:]:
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
                    # Add new worksheet
                    worksheet = spreadsheet.add_worksheet(title=worksheet_name, rows=1000, cols=26)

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
        all_attendee_keys = set()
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

        # Clear existing content and update with new data
        worksheet.clear()
        if rows:
            worksheet.update(rows, value_input_option='USER_ENTERED')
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