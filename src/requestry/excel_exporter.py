from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

import pandas as pd
from loguru import logger

from .config import EXCEL_FILENAME_PREFIX, EXCEL_FILE_EXTENSION

if TYPE_CHECKING:
    from .models import Event

def export_to_excel(events: list[Event], dry_run: bool = False) -> None:
    """
    Exports the scraped event data to an Excel file.

    Each event is saved in a separate sheet.

    Args:
        events: A list of Event objects to export.
        dry_run: If True, the Excel file will not be written.
    """
    if dry_run:
        logger.info("Dry run enabled. Displaying data summary instead of creating Excel file.")
        _display_data_summary(events)
        return

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{EXCEL_FILENAME_PREFIX}_{timestamp}{EXCEL_FILE_EXTENSION}"

    with pd.ExcelWriter(filename, engine="openpyxl") as writer:
        for event in events:
            if not event.bookings:
                logger.warning(f"No bookings found for event {event.event_id}. Skipping sheet creation.")
                continue

            records = []
            for booking in event.bookings:
                for child in booking.children:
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
                        "Phone": booking.phone,
                        "Booking_DateTime": booking.booking_date,
                        "Paid_Status": booking.paid_status,
                        "Child_Name": child.name,
                        "Child_DoB": child.date_of_birth,
                        "Special_Requirements": child.special_requirements,
                        "Check_In_Time": child.check_in_time,
                        **child.attendee_data,
                    }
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

    logger.info(f"Successfully exported data to {filename}")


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
    
    print(f"📈 OVERALL STATISTICS:")
    print(f"   • Total Events: {total_events}")
    print(f"   • Total Bookings: {total_bookings}")
    print(f"   • Total Children: {total_children}")
    print(f"   • Average Bookings per Event: {total_bookings / total_events:.1f}")
    if total_bookings > 0:
        print(f"   • Average Children per Booking: {total_children / total_bookings:.1f}")
    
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
                "Phone": booking.phone,
                "Booking_DateTime": booking.booking_date,
                "Paid_Status": booking.paid_status,
                "Child_Name": child.name,
                "Child_DoB": child.date_of_birth,
                "Special_Requirements": child.special_requirements,
                "Check_In_Time": child.check_in_time,
                **child.attendee_data,
            }
            records.append(record)
    
    if not records:
        print("   No child data available for this event.")
        return
    
    print(f"📊 Total rows for this event: {len(records)}")
    print(f"📋 Column count: {len(records[0])}")
    
    # Show column headers
    print(f"\n📝 COLUMN HEADERS:")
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
    
    print(f"\n📊 UNIQUE VALUES SUMMARY:")
    unique_bookings = len(set(record["Booking_ID"] for record in records))
    unique_customers = len(set(record["Customer_Name"] for record in records if record["Customer_Name"]))
    unique_children = len(set(record["Child_Name"] for record in records if record["Child_Name"]))
    
    print(f"   • Unique Bookings: {unique_bookings}")
    print(f"   • Unique Customers: {unique_customers}")
    print(f"   • Unique Children: {unique_children}")
    
    print("-" * 80)
