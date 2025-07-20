from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd
from loguru import logger

from .config import EXCEL_FILENAME_PREFIX, EXCEL_FILE_EXTENSION
from .diff_tracker import DataDiffTracker

if TYPE_CHECKING:
    from .models import Event

def export_to_excel(events: list[Event], dry_run: bool = False, enable_diff_tracking: bool = True) -> str | None:
    """
    Exports the scraped event data to an Excel file with optional diff tracking.

    Each event is saved in a separate sheet. If diff tracking is enabled and a previous
    file exists, a "Changes" sheet will be added with detected differences.

    Args:
        events: A list of Event objects to export.
        dry_run: If True, the Excel file will not be written.
        enable_diff_tracking: If True, compare with previous extract and track changes.

    Returns:
        Path to the created file, or None if dry_run is True.
    """
    if dry_run:
        logger.info("Dry run enabled. Displaying data summary instead of creating Excel file.")
        if enable_diff_tracking:
            _display_diff_summary(events)
        _display_data_summary(events)
        return None

    # Use fixed filename like Google Sheets uses fixed title
    filename = f"{EXCEL_FILENAME_PREFIX}{EXCEL_FILE_EXTENSION}"
    
    # Handle diff tracking
    changes_df = None
    if enable_diff_tracking:
        changes_df = _perform_diff_tracking(events, filename)

    # Read existing Changes sheet before opening writer (if file exists)
    existing_changes_df = _load_existing_changes_sheet(filename)

    with pd.ExcelWriter(filename, engine="openpyxl") as writer:
        for event in events:
            if not event.bookings:
                logger.warning(f"No bookings found for event {event.event_id}. Skipping sheet creation.")
                continue

            records = []
            for booking in event.bookings:
                for child in booking.children:
                    # Format phone as string to prevent Excel from converting to scientific notation
                    phone_formatted = f"'{booking.phone}" if booking.phone else ""
                    
                    record = {
                        "Event_Date": event.date,
                        "Event_ID": event.event_id,
                        "Location": event.location,
                        "Event_DateTime_Start": event.start_time,
                        "Event_DateTime_End": event.end_time,
                        "Booking_Status": booking.booking_status,
                        "Booking_ID": booking.booking_id,
                        "Customer_Name": booking.customer_name,
                        "Ticket_Count": booking.tickets,
                        "Address": booking.address,
                        "Email": booking.email,
                        "Phone": phone_formatted,
                        "Booking_DateTime": booking.booking_date,
                        "Paid_Status": booking.paid_status,
                        "Child_Name": child.name,
                        "Child_DoB": child.date_of_birth,
                        "Special_Requirements": child.special_requirements,
                        "Check_In_Time": child.check_in_time,
                    }
                    
                    # Add attendee data with special formatting for emergency contact details
                    for key, value in child.attendee_data.items():
                        # Format emergency contact details as string to prevent phone number conversion
                        if key == "Emergency contact details (name and phone number)" and value:
                            record[key] = f"'{value}"
                        else:
                            record[key] = value
                    records.append(record)
            
            if not records:
                logger.warning(f"No child data found for event {event.event_id}. Skipping sheet creation.")
                continue

            df = pd.DataFrame(records)
            # Sanitize sheet name - handle None values and invalid characters
            if event.date:
                sheet_name = event.date.replace("/", "-")
            else:
                sheet_name = f"Event_{event.event_id}"
            df.to_excel(writer, sheet_name=sheet_name[:31], index=False)  # Excel sheet names have a 31-char limit
        
        # Handle changes sheet - preserve historical data and add new changes
        _handle_changes_sheet(writer, filename, changes_df, enable_diff_tracking, existing_changes_df)

    logger.info(f"Successfully exported data to {filename}")
    return filename


def _display_data_summary(events: list[Event]) -> None:
    """
    Display a summary of the scraped data for dry-run mode.

    Args:
        events: A list of Event objects to summarize.
    """
    print("\n" + "="*80)
    print("📊 DATA EXPORT SUMMARY (DRY RUN)")
    print("="*80)
    
    if not events:
        print("❌ No events found to export.")
        return
    
    total_events = len(events)
    total_bookings = sum(len(event.bookings) for event in events)
    total_children = sum(len(booking.children) for event in events for booking in event.bookings)
    
    print("📈 OVERALL STATISTICS:")
    print(f"   • Total Events: {total_events}")
    print(f"   • Total Bookings: {total_bookings}")
    print(f"   • Total Children: {total_children}")
    print(f"   • Average Bookings per Event: {total_bookings / total_events:.1f}")
    if total_bookings > 0:
        print(f"   • Average Children per Booking: {total_children / total_bookings:.1f}")
    
    print("\n📋 EVENTS BREAKDOWN:")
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
            status_counts: dict[str, int] = {}
            for booking in event.bookings:
                status = booking.booking_status or "Unknown"
                status_counts[status] = status_counts.get(status, 0) + 1
            
            status_str = ", ".join([f"{status}: {count}" for status, count in status_counts.items()])
            print(f"      📊 Booking Status: {status_str}")
        
        print()  # Empty line between events
    
    # Show sample data for the first event with data
    for event in events:
        if event.bookings and any(booking.children for booking in event.bookings):
            _display_sample_data(event)
            break
    
    print("="*80)
    print("💡 Use --log-level DEBUG for detailed parsing information")
    print("💡 Remove --dry-run to create the actual Excel file")
    print("="*80)


def _display_sample_data(event: Event) -> None:
    """
    Display sample data rows for the first event with children.

    Args:
        event: An Event object with bookings and children to display.
    """
    print(f"📋 SAMPLE DATA FOR EVENT: {event.name or f'Event {event.event_id}'}")
    print("-" * 80)
    
    # Create the same records structure as the actual export
    records = []
    for booking in event.bookings:
        for child in booking.children:
            # Format phone as string to prevent Excel from converting to scientific notation
            phone_formatted = f"'{booking.phone}" if booking.phone else ""
            
            record = {
                "Event_Date": event.date,
                "Event_ID": event.event_id,
                "Location": event.location,
                "Event_DateTime_Start": event.start_time,
                "Event_DateTime_End": event.end_time,
                "Booking_Status": booking.booking_status,
                "Booking_ID": booking.booking_id,
                "Customer_Name": booking.customer_name,
                "Ticket_Count": booking.tickets,
                "Address": booking.address,
                "Email": booking.email,
                "Phone": phone_formatted,
                "Booking_DateTime": booking.booking_date,
                "Paid_Status": booking.paid_status,
                "Child_Name": child.name,
                "Child_DoB": child.date_of_birth,
                "Special_Requirements": child.special_requirements,
                "Check_In_Time": child.check_in_time,
            }
            
            # Add attendee data with special formatting for emergency contact details
            for key, value in child.attendee_data.items():
                # Format emergency contact details as string to prevent phone number conversion
                if key == "Emergency contact details (name and phone number)" and value:
                    record[key] = f"'{value}"
                else:
                    record[key] = value
            records.append(record)
    
    if not records:
        print("   No child data available for this event.")
        return
    
    print(f"📊 Total rows for this event: {len(records)}")
    print(f"📋 Column count: {len(records[0])}")
    
    # Show column headers
    print("\n📝 COLUMN HEADERS:")
    headers = list(records[0].keys())
    for i, header in enumerate(headers, 1):
        print(f"   {i:2d}. {header}")
    
    # Show first few rows
    sample_count = min(3, len(records))
    print(f"\n📋 FIRST {sample_count} ROWS:")
    
    for i, record in enumerate(records[:sample_count], 1):
        print(f"\n   ROW {i}:")
        for key, value in record.items():
            # Truncate long values for display
            display_value = str(value) if value is not None else "None"
            if len(display_value) > 50:
                display_value = display_value[:47] + "..."
            print(f"      {key}: {display_value}")
    
    if len(records) > sample_count:
        print(f"\n   ... and {len(records) - sample_count} more rows")
    
    print("\n📊 UNIQUE VALUES SUMMARY:")
    unique_bookings = len(set(record["Booking_ID"] for record in records))
    unique_customers = len(set(record["Customer_Name"] for record in records if record["Customer_Name"]))
    unique_children = len(set(record["Child_Name"] for record in records if record["Child_Name"]))
    
    print(f"   • Unique Bookings: {unique_bookings}")
    print(f"   • Unique Customers: {unique_customers}")
    print(f"   • Unique Children: {unique_children}")
    
    print("-" * 80)


def _load_existing_changes_sheet(filename: str) -> pd.DataFrame | None:
    """
    Load existing Changes sheet from Excel file if it exists.
    
    Args:
        filename: Path to the Excel file
        
    Returns:
        DataFrame with existing changes, or None if not found
    """
    from pathlib import Path
    
    existing_changes_df = None
    file_path = Path(filename)
    if file_path.exists():
        try:
            existing_changes_df = pd.read_excel(file_path, sheet_name="Changes")
            logger.info(f"Loaded {len(existing_changes_df)} existing change records from Excel file")
        except (ValueError, KeyError):
            # Changes sheet doesn't exist yet
            logger.info("No existing Changes sheet found in Excel file")
        except Exception as e:
            logger.warning(f"Could not load existing Changes sheet: {e}")
    else:
        logger.info("Excel file does not exist yet - no existing changes to load")
    
    return existing_changes_df


def _handle_changes_sheet(writer: pd.ExcelWriter, filename: str, changes_df: pd.DataFrame | None, enable_diff_tracking: bool, existing_changes_df: pd.DataFrame | None = None) -> None:
    """
    Handle the Changes sheet by preserving historical data and adding new changes.
    
    Args:
        writer: Excel writer object
        filename: Current Excel filename
        changes_df: DataFrame with new changes (if any)
        enable_diff_tracking: Whether diff tracking is enabled
        existing_changes_df: DataFrame with existing changes (if any)
    """
    from datetime import datetime
    
    # Use the existing_changes_df parameter passed in (already loaded before writer opened)
    
    # Prepare new changes data
    if changes_df is not None and not changes_df.empty:
        # We have new changes to add
        logger.info(f"Adding {len(changes_df)} new change records to Changes sheet")
        new_changes_df = changes_df.copy()
    elif enable_diff_tracking:
        # No changes detected - add a "no changes" record
        logger.info("No changes detected - adding 'no changes' record to Changes sheet")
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
    if existing_changes_df is not None and new_changes_df is not None:
        # Append new changes to existing ones
        combined_changes_df = pd.concat([existing_changes_df, new_changes_df], ignore_index=True)
        logger.info(f"Combined changes sheet will have {len(combined_changes_df)} total records")
    elif new_changes_df is not None:
        # Only new changes (no existing sheet)
        combined_changes_df = new_changes_df
        logger.info(f"Creating new Changes sheet with {len(combined_changes_df)} records")
    elif existing_changes_df is not None:
        # Only existing changes (no new changes and diff tracking disabled)
        combined_changes_df = existing_changes_df
        logger.info(f"Preserving existing Changes sheet with {len(combined_changes_df)} records")
    else:
        # No changes at all
        combined_changes_df = None
    
    # Write the changes sheet if we have any data
    if combined_changes_df is not None:
        combined_changes_df.to_excel(writer, sheet_name="Changes", index=False)
        logger.info(f"Successfully wrote Changes sheet with {len(combined_changes_df)} records")


def _perform_diff_tracking(events: list[Event], current_filename: str) -> pd.DataFrame | None:
    """
    Perform diff tracking by comparing current events with existing Excel file.
    
    Args:
        events: Current events data
        current_filename: Name of the file being created
        
    Returns:
        DataFrame with changes if any found, None otherwise
    """
    try:
        # Check if the current file already exists (for comparison)
        previous_file = Path(current_filename)
        if not previous_file.exists():
            logger.info("No previous extract found - all records will be treated as new")
            return None
        
        logger.info(f"Comparing with previous extract: {previous_file}")
        
        # Initialize diff tracker
        diff_tracker = DataDiffTracker(enable_field_level_tracking=True)
        
        # Compare extracts
        changes = diff_tracker.compare_extracts(events, previous_file)
        
        if not changes:
            logger.info("No differences detected between current and previous extract")
            return None
        
        # Convert changes to DataFrame
        changes_df = diff_tracker.export_changes_to_dataframe(changes)
        logger.info(f"Detected {len(changes)} total changes")
        
        return changes_df
        
    except Exception as e:
        logger.error(f"Error during diff tracking: {e}")
        logger.debug("Continuing without diff tracking")
        return None



def _display_diff_summary(events: list[Event]) -> None:
    """
    Display diff tracking summary in dry-run mode.
    
    Args:
        events: Current events data
    """
    logger.info("Performing diff analysis for dry-run...")
    
    try:
        # Use the fixed filename for comparison
        fixed_filename = f"{EXCEL_FILENAME_PREFIX}{EXCEL_FILE_EXTENSION}"
        previous_file = Path(fixed_filename)
        if not previous_file.exists():
            print("\n" + "="*80)
            print("🔍 DIFF TRACKING SUMMARY")
            print("="*80)
            print("📝 No previous extract found - all records would be marked as NEW")
            print(f"📋 Looking for file: {fixed_filename}")
            print("="*80)
            return
        
        diff_tracker = DataDiffTracker(enable_field_level_tracking=True)
        changes = diff_tracker.compare_extracts(events, previous_file)
        
        print("\n" + "="*80)
        print("🔍 DIFF TRACKING SUMMARY")
        print("="*80)
        print(f"📂 Previous extract: {previous_file.name}")
        print(f"📊 Total changes detected: {len(changes)}")
        
        if changes:
            # Count changes by type
            change_counts: dict[str, int] = {}
            for change in changes:
                change_type = change.change_type.value
                change_counts[change_type] = change_counts.get(change_type, 0) + 1
            
            print("\n📈 CHANGE BREAKDOWN:")
            for change_type, count in change_counts.items():
                print(f"   • {change_type}: {count} records")
            
            # Show some example changes
            print("\n📋 SAMPLE CHANGES (first 5):")
            for i, change in enumerate(changes[:5], 1):
                print(f"   {i}. {change.change_type.value}: {change.record_key}")
                if change.field_changes:
                    field_count = len(change.field_changes)
                    if field_count <= 3:
                        for field, (old, new) in change.field_changes.items():
                            print(f"      • {field}: '{old}' → '{new}'")
                    else:
                        print(f"      • {field_count} fields changed")
            
            if len(changes) > 5:
                print(f"   ... and {len(changes) - 5} more changes")
                
        else:
            print("✅ No changes detected - data is identical to previous extract")
        
        print("="*80)
        
    except Exception as e:
        logger.error(f"Error during diff analysis: {e}")
        print("\n" + "="*80)
        print("🔍 DIFF TRACKING SUMMARY")
        print("="*80)
        print(f"❌ Error during diff analysis: {e}")
        print("="*80)
