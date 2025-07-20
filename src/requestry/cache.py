"""
Cache module for storing and loading scraped event data using parquet files.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd
from loguru import logger

if TYPE_CHECKING:
    from .models import Event


def events_to_dataframe(events: list[Event]) -> pd.DataFrame:
    """
    Convert a list of Event objects to a pandas DataFrame.
    
    This creates a flattened structure similar to what's used for Excel export,
    where each row represents either a booking or a child record.
    
    Args:
        events: List of Event objects to convert
        
    Returns:
        DataFrame with flattened event data
    """
    records = []
    
    for event in events:
        logger.debug(f"Converting event {event.event_id} to DataFrame records")
        
        if not event.bookings:
            # Event with no bookings - create a single record
            records.append({
                "Event_ID": event.event_id,
                "Event_Name": event.name,
                "Event_Date": event.date,
                "Event_Location": event.location,
                "Event_Venue": event.venue,
                "Event_Start_Date": event.start_date.isoformat() if event.start_date else None,
                "Event_End_Date": event.end_date.isoformat() if event.end_date else None,
                "Event_Start_Time": event.start_time.isoformat() if event.start_time else None,
                "Event_End_Time": event.end_time.isoformat() if event.end_time else None,
                "Booking_ID": None,
                "Customer_Name": None,
                "Tickets": None,
                "Address": None,
                "Email": None,
                "Phone": None,
                "Booking_DateTime": None,
                "Booking_Status": None,
                "Paid_Status": None,
                "Child_Name": None,
                "Child_DoB": None,
                "Child_Gender": None,
                "Child_Medical_Conditions": None,
                "Child_Special_Requirements": None,
                "Child_Check_In_Time": None,
                "Child_Attendee_Data": None,
            })
            continue
            
        for booking in event.bookings:
            if not booking.children:
                # Booking without children
                records.append({
                    "Event_ID": event.event_id,
                    "Event_Name": event.name,
                    "Event_Date": event.date,
                    "Event_Location": event.location,
                    "Event_Venue": event.venue,
                    "Event_Start_Date": event.start_date.isoformat() if event.start_date else None,
                    "Event_End_Date": event.end_date.isoformat() if event.end_date else None,
                    "Event_Start_Time": event.start_time.isoformat() if event.start_time else None,
                    "Event_End_Time": event.end_time.isoformat() if event.end_time else None,
                    "Booking_ID": booking.booking_id,
                    "Customer_Name": booking.customer_name,
                    "Tickets": booking.tickets,
                    "Address": booking.address,
                    "Email": booking.email,
                    "Phone": booking.phone,
                    "Booking_DateTime": booking.booking_date.isoformat() if booking.booking_date else None,
                    "Booking_Status": booking.booking_status,
                    "Paid_Status": booking.paid_status,
                    "Child_Name": None,
                    "Child_DoB": None,
                    "Child_Gender": None,
                    "Child_Medical_Conditions": None,
                    "Child_Special_Requirements": None,
                    "Child_Check_In_Time": None,
                    "Child_Attendee_Data": None,
                })
            else:
                # Booking with children
                for child in booking.children:
                    records.append({
                        "Event_ID": event.event_id,
                        "Event_Name": event.name,
                        "Event_Date": event.date,
                        "Event_Location": event.location,
                        "Event_Venue": event.venue,
                        "Event_Start_Date": event.start_date.isoformat() if event.start_date else None,
                        "Event_End_Date": event.end_date.isoformat() if event.end_date else None,
                        "Event_Start_Time": event.start_time.isoformat() if event.start_time else None,
                        "Event_End_Time": event.end_time.isoformat() if event.end_time else None,
                        "Booking_ID": booking.booking_id,
                        "Customer_Name": booking.customer_name,
                        "Tickets": booking.tickets,
                        "Address": booking.address,
                        "Email": booking.email,
                        "Phone": booking.phone,
                        "Booking_DateTime": booking.booking_date.isoformat() if booking.booking_date else None,
                        "Booking_Status": booking.booking_status,
                        "Paid_Status": booking.paid_status,
                        "Child_Name": child.name,
                        "Child_DoB": child.date_of_birth.isoformat() if child.date_of_birth else None,
                        "Child_Gender": child.gender,
                        "Child_Medical_Conditions": child.medical_conditions,
                        "Child_Special_Requirements": child.special_requirements,
                        "Child_Check_In_Time": child.check_in_time,
                        "Child_Attendee_Data": json.dumps(child.attendee_data) if child.attendee_data else None,
                    })
    
    logger.debug(f"Created DataFrame with {len(records)} records from {len(events)} events")
    return pd.DataFrame(records)


def dataframe_to_events(df: pd.DataFrame) -> list[Event]:
    """
    Convert a DataFrame back to a list of Event objects.
    
    Args:
        df: DataFrame with flattened event data
        
    Returns:
        List of reconstructed Event objects
    """
    from datetime import datetime, date, time
    from .models import Event, Booking, Child
    
    events = {}
    
    for _, row in df.iterrows():
        event_id = row["Event_ID"]
        
        # Create or get existing event
        if event_id not in events:
            # Parse datetime fields
            start_date = None
            end_date = None
            start_time = None
            end_time = None
            
            if pd.notna(row["Event_Start_Date"]) and row["Event_Start_Date"]:
                start_date = date.fromisoformat(row["Event_Start_Date"])
            if pd.notna(row["Event_End_Date"]) and row["Event_End_Date"]:
                end_date = date.fromisoformat(row["Event_End_Date"])
            if pd.notna(row["Event_Start_Time"]) and row["Event_Start_Time"]:
                start_time = time.fromisoformat(row["Event_Start_Time"])
            if pd.notna(row["Event_End_Time"]) and row["Event_End_Time"]:
                end_time = time.fromisoformat(row["Event_End_Time"])
            
            events[event_id] = Event(
                event_id=event_id,
                name=row["Event_Name"] if pd.notna(row["Event_Name"]) else None,
                date=row["Event_Date"] if pd.notna(row["Event_Date"]) else None,
                location=row["Event_Location"] if pd.notna(row["Event_Location"]) else None,
                venue=row["Event_Venue"] if pd.notna(row["Event_Venue"]) else None,
                start_date=start_date,
                end_date=end_date,
                start_time=start_time,
                end_time=end_time,
            )
        
        event = events[event_id]
        
        # Skip if no booking data
        if pd.isna(row["Booking_ID"]):
            continue
            
        booking_id = row["Booking_ID"]
        
        # Find or create booking
        booking = None
        for existing_booking in event.bookings:
            if existing_booking.booking_id == booking_id:
                booking = existing_booking
                break
        
        if booking is None:
            # Parse booking datetime
            booking_date = None
            if pd.notna(row["Booking_DateTime"]) and row["Booking_DateTime"]:
                booking_date = datetime.fromisoformat(row["Booking_DateTime"])
            
            booking = Booking(
                booking_id=booking_id,
                customer_name=row["Customer_Name"] if pd.notna(row["Customer_Name"]) else None,
                tickets=row["Tickets"] if pd.notna(row["Tickets"]) else None,
                address=row["Address"] if pd.notna(row["Address"]) else None,
                email=row["Email"] if pd.notna(row["Email"]) else None,
                phone=row["Phone"] if pd.notna(row["Phone"]) else None,
                booking_date=booking_date,
                booking_status=row["Booking_Status"] if pd.notna(row["Booking_Status"]) else None,
                paid_status=row["Paid_Status"] if pd.notna(row["Paid_Status"]) else None,
            )
            event.bookings.append(booking)
        
        # Add child if present
        if pd.notna(row["Child_Name"]) and row["Child_Name"]:
            # Parse child date of birth
            child_dob = None
            if pd.notna(row["Child_DoB"]) and row["Child_DoB"]:
                child_dob = date.fromisoformat(row["Child_DoB"])
            
            # Parse attendee data
            attendee_data = {}
            if pd.notna(row["Child_Attendee_Data"]) and row["Child_Attendee_Data"]:
                try:
                    attendee_data = json.loads(row["Child_Attendee_Data"])
                except json.JSONDecodeError:
                    logger.warning(f"Failed to parse attendee data for child {row['Child_Name']}")
            
            child = Child(
                name=row["Child_Name"],
                date_of_birth=child_dob,
                gender=row["Child_Gender"] if pd.notna(row["Child_Gender"]) else None,
                medical_conditions=row["Child_Medical_Conditions"] if pd.notna(row["Child_Medical_Conditions"]) else None,
                special_requirements=row["Child_Special_Requirements"] if pd.notna(row["Child_Special_Requirements"]) else None,
                check_in_time=row["Child_Check_In_Time"] if pd.notna(row["Child_Check_In_Time"]) else None,
                attendee_data=attendee_data,
            )
            booking.children.append(child)
    
    events_list = list(events.values())
    logger.debug(f"Reconstructed {len(events_list)} events from DataFrame with {len(df)} rows")
    return events_list


def save_events_to_cache(events: list[Event], cache_file: str) -> None:
    """
    Save events to a parquet cache file.
    
    Args:
        events: List of Event objects to cache
        cache_file: Path to the cache file
    """
    logger.info(f"Saving {len(events)} events to cache file: {cache_file}")
    
    try:
        # Convert events to DataFrame
        df = events_to_dataframe(events)
        
        # Save to parquet file
        df.to_parquet(cache_file, engine='pyarrow', index=False)
        
        logger.info(f"Successfully saved {len(df)} records to cache file: {cache_file}")
        
    except Exception as e:
        logger.error(f"Failed to save events to cache file {cache_file}: {e}")
        raise


def load_events_from_cache(cache_file: str) -> list[Event] | None:
    """
    Load events from a parquet cache file.
    
    Args:
        cache_file: Path to the cache file
        
    Returns:
        List of Event objects if successful, None if file doesn't exist or error occurs
    """
    cache_path = Path(cache_file)
    
    if not cache_path.exists():
        logger.debug(f"Cache file does not exist: {cache_file}")
        return None
    
    logger.info(f"Loading events from cache file: {cache_file}")
    
    try:
        # Load DataFrame from parquet
        df = pd.read_parquet(cache_file, engine='pyarrow')
        
        # Convert back to events
        events = dataframe_to_events(df)
        
        logger.info(f"Successfully loaded {len(events)} events from cache file: {cache_file}")
        return events
        
    except Exception as e:
        logger.error(f"Failed to load events from cache file {cache_file}: {e}")
        return None


def should_use_cache() -> bool:
    """
    Check if parquet caching is enabled via environment variable.
    
    Returns:
        True if caching is enabled, False otherwise
    """
    from .config import ENABLE_PARQUET_CACHE
    return ENABLE_PARQUET_CACHE


def get_cache_file_path() -> str:
    """
    Get the path to the cache file.
    
    Returns:
        Path to the cache file
    """
    from .config import PARQUET_CACHE_FILE
    return PARQUET_CACHE_FILE


def clear_cache(cache_file: str | None = None) -> None:
    """
    Clear the cache by deleting the cache file.
    
    Args:
        cache_file: Path to cache file, uses default if None
    """
    if cache_file is None:
        cache_file = get_cache_file_path()
    
    cache_path = Path(cache_file)
    
    if cache_path.exists():
        cache_path.unlink()
        logger.info(f"Cleared cache file: {cache_file}")
    else:
        logger.debug(f"Cache file does not exist: {cache_file}")