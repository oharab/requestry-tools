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
        logger.info("Dry run enabled. Skipping Excel export.")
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
                        "Child_DoB": child.dob,
                        "Special_Requirements": child.special_requirements,
                        "Check_In_Time": child.check_in_time,
                        **child.attendee_data,
                    }
                    records.append(record)
            
            if not records:
                logger.warning(f"No child data found for event {event.event_id}. Skipping sheet creation.")
                continue

            df = pd.DataFrame(records)
            sheet_name = event.date.replace("/", "-")  # Sanitize sheet name
            df.to_excel(writer, sheet_name=sheet_name[:31], index=False)  # Sheet names have a 31-char limit

    logger.info(f"Successfully exported data to {filename}")
