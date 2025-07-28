"""
Data diff tracking module for identifying changes between extracts.

This module implements Change Data Capture (CDC) functionality to track
differences between successive data extracts, following ETL best practices.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd

from .models import Booking, Child, Event

# Get logger for this module
logger = logging.getLogger(__name__)


class ChangeType(Enum):
    """Types of changes that can be detected."""
    INSERT = "INSERT"
    UPDATE = "UPDATE"
    DELETE = "DELETE"


@dataclass
class RecordKey:
    """Composite key for uniquely identifying records."""
    event_id: int
    booking_id: int
    child_name: str | None = None  # None for booking-level records
    
    def __str__(self) -> str:
        """String representation for logging and debugging."""
        if self.child_name:
            return f"Event:{self.event_id}/Booking:{self.booking_id}/Child:{self.child_name}"
        return f"Event:{self.event_id}/Booking:{self.booking_id}"
    
    def __hash__(self) -> int:
        """Hash for use in sets and dict keys."""
        return hash((self.event_id, self.booking_id, self.child_name))


@dataclass
class ChangeRecord:
    """Represents a detected change between extracts."""
    record_key: RecordKey
    change_type: ChangeType
    timestamp: datetime
    field_changes: Dict[str, Tuple[Any, Any]] = field(default_factory=dict)  # field_name: (old_value, new_value)
    
    def add_field_change(self, field_name: str, old_value: Any, new_value: Any) -> None:
        """Add a field-level change to this record."""
        self.field_changes[field_name] = (old_value, new_value)


class DataDiffTracker:
    """
    Main class for tracking differences between data extracts.
    
    Implements CDC pattern for ETL pipelines with configurable comparison strategies.
    """
    
    def __init__(self, enable_field_level_tracking: bool = True):
        """
        Initialize the diff tracker.
        
        Args:
            enable_field_level_tracking: Whether to track individual field changes
        """
        self.enable_field_level_tracking = enable_field_level_tracking
        self.changes: List[ChangeRecord] = []
    
    def compare_extracts(self, current_events: List[Event], previous_file_path: Path) -> List[ChangeRecord]:
        """
        Compare current extract with previous extract from file.
        
        Args:
            current_events: Current extract data
            previous_file_path: Path to previous extract file
            
        Returns:
            List of detected changes
        """
        logger.info(f"Starting diff comparison with previous extract: {previous_file_path}")
        
        if not previous_file_path.exists():
            logger.info("No previous extract found - treating all records as new")
            return self._create_insert_records(current_events)
        
        # Load previous data
        previous_data = self._load_previous_data(previous_file_path)
        current_data = self._normalize_current_data(current_events)
        
        logger.debug(f"Current data has {len(current_data)} records")
        logger.debug(f"Previous data has {len(previous_data)} records")
        
        # Log sample record structures for debugging
        if current_data:
            sample_current_key = next(iter(current_data))
            sample_current_record = current_data[sample_current_key]
            logger.debug(f"Sample current record key: {sample_current_key}")
            logger.debug(f"Sample current record fields: {list(sample_current_record.keys())}")
            logger.debug(f"Sample current record: {dict(list(sample_current_record.items())[:5])}")  # First 5 fields
        
        if previous_data:
            sample_previous_key = next(iter(previous_data))
            sample_previous_record = previous_data[sample_previous_key]
            logger.debug(f"Sample previous record key: {sample_previous_key}")
            logger.debug(f"Sample previous record fields: {list(sample_previous_record.keys())}")
            logger.debug(f"Sample previous record: {dict(list(sample_previous_record.items())[:5])}")  # First 5 fields
        
        # Perform comparison
        changes = self._detect_changes(current_data, previous_data)
        
        logger.info(f"Detected {len(changes)} changes between extracts")
        self._log_change_summary(changes)
        
        return changes
    
    def compare_with_dataframe(self, current_events: List[Event], previous_data_records: List[Dict[str, Any]] | None) -> List[ChangeRecord]:
        """
        Compare current extract with previous data from Google Sheets records.
        
        This method is designed for cloud-first Google Sheets integration and avoids
        the Excel file round-trip that can cause data fidelity issues.
        
        Args:
            current_events: Current extract data
            previous_data_records: Previous data as list of record dictionaries from Google Sheets
            
        Returns:
            List of detected changes
        """
        logger.info("Starting Google Sheets diff comparison")
        
        if not previous_data_records:
            logger.info("No previous Google Sheets data found - treating all records as new")
            return self._create_insert_records(current_events)
        
        # Convert previous records to normalized format
        previous_data = self._normalize_records_to_dict(previous_data_records)
        current_data = self._normalize_current_data(current_events)
        
        logger.debug(f"Current data has {len(current_data)} records")
        logger.debug(f"Previous data has {len(previous_data)} records")
        
        # Log sample record structures for debugging
        if current_data:
            sample_current_key = next(iter(current_data))
            sample_current_record = current_data[sample_current_key]
            logger.debug(f"Sample current record key: {sample_current_key}")
            logger.debug(f"Sample current record fields: {list(sample_current_record.keys())}")
            logger.debug(f"Sample current record: {dict(list(sample_current_record.items())[:5])}")  # First 5 fields
        
        if previous_data:
            sample_previous_key = next(iter(previous_data))
            sample_previous_record = previous_data[sample_previous_key]
            logger.debug(f"Sample previous record key: {sample_previous_key}")
            logger.debug(f"Sample previous record fields: {list(sample_previous_record.keys())}")
            logger.debug(f"Sample previous record: {dict(list(sample_previous_record.items())[:5])}")  # First 5 fields
        
        # Perform comparison
        changes = self._detect_changes(current_data, previous_data)
        
        logger.info(f"Detected {len(changes)} changes between extracts")
        self._log_change_summary(changes)
        
        return changes
    
    def _create_insert_records(self, events: List[Event]) -> List[ChangeRecord]:
        """Create INSERT records for all data (when no previous extract exists)."""
        changes = []
        timestamp = datetime.now()
        
        for event in events:
            for booking in event.bookings:
                # Only add child-level INSERTs to match Google Sheets export structure
                for child in booking.children:
                    if child.name:
                        child_key = RecordKey(event.event_id, booking.booking_id, child.name)
                        changes.append(ChangeRecord(child_key, ChangeType.INSERT, timestamp))
        
        return changes
    
    def _load_previous_data(self, file_path: Path) -> Dict[RecordKey, Dict[str, Any]]:
        """
        Load and normalize previous extract data from file.
        
        Note: This method is kept for backward compatibility with tests but is deprecated.
        For Google Sheets integration, use compare_with_dataframe() instead.
        
        Args:
            file_path: Path to previous Excel/CSV file
            
        Returns:
            Normalized data keyed by RecordKey
        """
        logger.debug(f"Loading previous data from {file_path} (legacy file-based comparison)")
        
        try:
            # Try to load as Excel first
            if file_path.suffix.lower() == '.xlsx':
                # Read all sheets and combine them
                all_sheets = pd.read_excel(file_path, sheet_name=None)  # None means all sheets
                
                # Combine all sheets into a single DataFrame, excluding the "Changes" sheet
                dataframes = []
                for sheet_name, sheet_df in all_sheets.items():
                    if sheet_name.lower() != 'changes':  # Skip the Changes sheet
                        logger.debug(f"Loading sheet '{sheet_name}' with {len(sheet_df)} rows")
                        dataframes.append(sheet_df)
                
                if not dataframes:
                    logger.warning("No data sheets found in Excel file")
                    return {}
                
                # Concatenate all data sheets
                df = pd.concat(dataframes, ignore_index=True)
                logger.debug(f"Combined {len(dataframes)} sheets into {len(df)} total rows")
            else:
                df = pd.read_csv(file_path)
                
            return self._normalize_dataframe_to_records(df)
            
        except Exception as e:
            logger.error(f"Failed to load previous data from {file_path}: {e}")
            return {}
    
    def _normalize_current_data(self, events: List[Event]) -> Dict[RecordKey, Dict[str, Any]]:
        """
        Normalize current extract data to standard format.
        
        Only create child-level records to match Google Sheets export structure.
        
        Args:
            events: Current event data
            
        Returns:
            Normalized data keyed by RecordKey
        """
        records = {}
        
        for event in events:
            for booking in event.bookings:
                # Only create child-level records to match Google Sheets export
                for child in booking.children:
                    if child.name:
                        child_key = RecordKey(event.event_id, booking.booking_id, child.name)
                        records[child_key] = self._child_to_dict(event, booking, child)
        
        return records
    
    def _normalize_dataframe_to_records(self, df: pd.DataFrame) -> Dict[RecordKey, Dict[Any, Any]]:
        """
        Convert DataFrame back to normalized record format.
        
        Args:
            df: DataFrame from previous extract
            
        Returns:
            Normalized records keyed by RecordKey
        """
        records = {}
        
        for _, row in df.iterrows():
            # Extract key components - use Excel export column names
            event_id = int(row.get('Event_ID', 0))
            booking_id = int(row.get('Booking_ID', 0))
            child_name = row.get('Child_Name') if pd.notna(row.get('Child_Name')) else None
            
            key = RecordKey(event_id, booking_id, child_name)
            
            # Convert row to dict, handling NaN values
            record: dict[str, Any] = {}
            for col, value in row.items():
                col_str = str(col)  # Ensure column name is string
                if pd.isna(value):
                    record[col_str] = None
                else:
                    record[col_str] = value
            
            records[key] = record
        
        return records
    
    def _normalize_records_to_dict(self, records_list: List[Dict[str, Any]]) -> Dict[RecordKey, Dict[str, Any]]:
        """
        Convert Google Sheets records list to normalized record format.
        
        Args:
            records_list: List of record dictionaries from Google Sheets
            
        Returns:
            Normalized records keyed by RecordKey
        """
        records = {}
        
        for record_dict in records_list:
            # Extract key components - use Google Sheets column names
            event_id = int(record_dict.get('Event_ID', 0)) if record_dict.get('Event_ID') else 0
            booking_id = int(record_dict.get('Booking_ID', 0)) if record_dict.get('Booking_ID') else 0
            child_name = record_dict.get('Child_Name') if record_dict.get('Child_Name') else None
            
            # Skip records without proper IDs
            if event_id == 0 or booking_id == 0:
                logger.debug(f"Skipping record with invalid IDs: Event_ID={event_id}, Booking_ID={booking_id}")
                continue
            
            key = RecordKey(event_id, booking_id, child_name)
            
            # Normalize the record values
            normalized_record: Dict[str, Any] = {}
            for col, value in record_dict.items():
                # Handle empty strings and None values consistently
                if value == '' or value is None:
                    normalized_record[col] = None
                else:
                    normalized_record[col] = value
            
            records[key] = normalized_record
        
        logger.debug(f"Normalized {len(records_list)} Google Sheets records to {len(records)} keyed records")
        return records
    
    def _detect_changes(self, current: Dict[RecordKey, Dict[str, Any]], 
                       previous: Dict[RecordKey, Dict[str, Any]]) -> List[ChangeRecord]:
        """
        Detect changes between current and previous data.
        
        Args:
            current: Current normalized data
            previous: Previous normalized data
            
        Returns:
            List of detected changes
        """
        changes = []
        timestamp = datetime.now()
        
        current_keys = set(current.keys())
        previous_keys = set(previous.keys())
        
        logger.debug("Key comparison:")
        logger.debug(f"  Current keys: {len(current_keys)}")
        logger.debug(f"  Previous keys: {len(previous_keys)}")
        logger.debug(f"  Common keys: {len(current_keys & previous_keys)}")
        logger.debug(f"  New keys: {len(current_keys - previous_keys)}")
        logger.debug(f"  Deleted keys: {len(previous_keys - current_keys)}")
        
        # Detect INSERTs (in current but not in previous)
        insert_keys = current_keys - previous_keys
        logger.debug(f"INSERT records: {len(insert_keys)}")
        for key in insert_keys:
            logger.debug(f"  INSERT: {key}")
            changes.append(ChangeRecord(key, ChangeType.INSERT, timestamp))
        
        # Detect DELETEs (in previous but not in current)
        delete_keys = previous_keys - current_keys
        logger.debug(f"DELETE records: {len(delete_keys)}")
        for key in delete_keys:
            logger.debug(f"  DELETE: {key}")
            changes.append(ChangeRecord(key, ChangeType.DELETE, timestamp))
        
        # Detect UPDATEs (in both, but with differences)
        common_keys = current_keys & previous_keys
        logger.debug(f"Checking {len(common_keys)} common records for updates...")
        
        update_count = 0
        for key in common_keys:
            change_record = self._compare_records(key, current[key], previous[key], timestamp)
            if change_record:
                changes.append(change_record)
                update_count += 1
                logger.debug(f"  UPDATE: {key}")
            else:
                logger.debug(f"  UNCHANGED: {key}")
        
        logger.debug(f"UPDATE records: {update_count}")
        
        return changes
    
    def _compare_records(self, key: RecordKey, current_record: Dict[str, Any], 
                        previous_record: Dict[str, Any], timestamp: datetime) -> ChangeRecord | None:
        """
        Compare two records and detect field-level changes.
        
        Args:
            key: Record key
            current_record: Current record data
            previous_record: Previous record data
            timestamp: Change timestamp
            
        Returns:
            ChangeRecord if differences found, None otherwise
        """
        field_changes = {}
        
        # Get all fields from both records
        all_fields = set(current_record.keys()) | set(previous_record.keys())
        
        logger.debug(f"Comparing record {key}:")
        logger.debug(f"  Current fields: {len(current_record.keys())} - {list(current_record.keys())}")
        logger.debug(f"  Previous fields: {len(previous_record.keys())} - {list(previous_record.keys())}")
        logger.debug(f"  All fields to check: {len(all_fields)}")
        
        different_fields = []
        for field_name in all_fields:
            current_value = current_record.get(field_name)
            previous_value = previous_record.get(field_name)
            
            # Special handling for phone number fields (handle trailing spaces)
            if field_name.strip() in ('Phone', 'Emergency contact details (name and phone number)', 'Doctor details (name and phone number)'):
                current_normalized = self._normalize_phone_value(current_value)
                previous_normalized = self._normalize_phone_value(previous_value)
            else:
                # Normalize values for comparison
                current_normalized = self._normalize_value(current_value)
                previous_normalized = self._normalize_value(previous_value)
            
            if current_normalized != previous_normalized:
                different_fields.append(field_name)
                logger.debug(f"    DIFF in {field_name}:")
                logger.debug(f"      Current: {repr(current_value)} -> normalized: {repr(current_normalized)}")
                logger.debug(f"      Previous: {repr(previous_value)} -> normalized: {repr(previous_normalized)}")
                
                if self.enable_field_level_tracking:
                    field_changes[field_name] = (previous_value, current_value)
            else:
                logger.debug(f"    SAME {field_name}: {repr(current_normalized)}")
        
        if field_changes:
            logger.debug(f"  Result: UPDATE detected - {len(different_fields)} fields changed: {different_fields}")
            change_record = ChangeRecord(key, ChangeType.UPDATE, timestamp)
            change_record.field_changes = field_changes
            return change_record
        else:
            logger.debug("  Result: NO CHANGES")
        
        return None
    
    def _normalize_value(self, value: Any) -> Any:
        """
        Normalize a value for comparison (handle NaN, None, empty strings, etc.).
        
        Args:
            value: Value to normalize
            
        Returns:
            Normalized value
        """
        if pd.isna(value) or value is None or value == "":
            return None
        
        # Handle boolean values - convert to consistent string format
        if isinstance(value, bool):
            return str(value).lower()  # True -> 'true', False -> 'false'
        
        # Convert datetime-related objects to consistent date-only format for comparison
        if isinstance(value, datetime):
            # For datetime objects, extract just the date part
            return value.date().isoformat()
        
        # Handle pandas Timestamp objects  
        if hasattr(value, 'date') and callable(getattr(value, 'date')):
            # This handles pandas Timestamp objects
            return value.date().isoformat()
        
        # Handle date objects from datetime module  
        from datetime import date, time
        if isinstance(value, date):
            return value.isoformat()
        
        # Handle time objects from datetime module - convert to string format like Excel
        if isinstance(value, time):
            return value.strftime('%H:%M:%S')
        
        # Strip whitespace from strings and handle special cases
        if isinstance(value, str):
            stripped = value.strip()
            
            # Convert empty strings and "None" variants to None for consistency
            if stripped == '' or stripped.lower() in ('none', 'null', 'n/a', 'na'):
                return None
            
            # Convert string boolean representations
            if stripped.lower() in ('true', 'false'):
                return stripped.lower()
            
            # Try to parse datetime strings from Google Sheets (format: "16/06/2025 12:40:36")
            if '/' in stripped and ':' in stripped and len(stripped) >= 16:
                from datetime import datetime as dt_class
                try:
                    # Try DD/MM/YYYY HH:MM:SS format first
                    if stripped.count('/') == 2 and stripped.count(':') == 2:
                        parsed_dt = dt_class.strptime(stripped, '%d/%m/%Y %H:%M:%S')
                        return parsed_dt.date().isoformat()  # Return just date part for comparison consistency
                except ValueError:
                    try:
                        # Try MM/DD/YYYY HH:MM:SS format
                        parsed_dt = dt_class.strptime(stripped, '%m/%d/%Y %H:%M:%S')
                        return parsed_dt.date().isoformat()
                    except ValueError:
                        pass  # Not a datetime string, continue with other parsing
            
            # Try to parse date-only strings (format: "16/06/2025")
            if '/' in stripped and ':' not in stripped and len(stripped) >= 8:
                from datetime import datetime as dt_class
                try:
                    # Try DD/MM/YYYY format first
                    if stripped.count('/') == 2:
                        parsed_dt = dt_class.strptime(stripped, '%d/%m/%Y')
                        return parsed_dt.date().isoformat()
                except ValueError:
                    try:
                        # Try MM/DD/YYYY format
                        parsed_dt = dt_class.strptime(stripped, '%m/%d/%Y')
                        return parsed_dt.date().isoformat()
                    except ValueError:
                        pass  # Not a date string, continue with other parsing
            
            # Normalize time strings to consistent format (remove microseconds if present)
            if ':' in stripped and (len(stripped) <= 8 or stripped.count(':') == 2):
                try:
                    # Try to parse as time and reformat
                    from datetime import time as datetime_time
                    parsed_time = datetime_time.fromisoformat(stripped.split('.')[0])  # Remove microseconds if present
                    return parsed_time.strftime('%H:%M:%S')
                except ValueError:
                    pass  # Not a time string, continue with normal string handling
            
            return stripped
        
        # Convert numeric types to consistent format
        if isinstance(value, (int, float)) and pd.notna(value):
            return value
        
        return value
    
    def _normalize_phone_value(self, value: Any) -> Any:
        """
        Normalize phone number values for comparison.
        
        Handles different formats:
        - Float: 7450214749.0 -> '07450214749' (assumes UK mobile, adds leading 0)
        - String with quote prefix: "'07450214749" -> '07450214749'
        - Plain string: "07450214749" -> '07450214749'
        - None/NaN -> None
        
        Args:
            value: Phone value to normalize
            
        Returns:
            Normalized phone value as string with consistent format
        """
        if pd.isna(value) or value is None or value == "":
            return None
        
        # Handle float phone numbers (remove .0 suffix and format consistently)
        if isinstance(value, float):
            # Convert to string and remove decimal if it's .0
            phone_str = str(int(value)) if value.is_integer() else str(value)
            
            # Handle international format (447xxxxxxxxx -> 07xxxxxxxxx)
            if len(phone_str) >= 12 and phone_str.startswith('44'):
                uk_number = '0' + phone_str[2:]  # Remove 44, add 0
                return uk_number
            
            # For UK numbers that lost leading zero, add it back
            # Mobile numbers: 07xxx (10 digits starting with 7)
            # Landline numbers: 01xxx, 02xxx, 03xxx (10 digits starting with 1, 2, or 3)
            if len(phone_str) == 10 and phone_str[0] in '1237':
                phone_str = '0' + phone_str
            return phone_str
        
        # Handle string phone numbers
        if isinstance(value, str):
            stripped = value.strip()
            # Remove quote prefix if present
            if stripped.startswith("'"):
                stripped = stripped[1:]  # Remove the leading quote
            
            # Handle "None" variants for phone fields (normalize to None)
            if stripped == '' or stripped.lower() in ('none', 'null', 'n/a', 'na'):
                return None
            
            # Handle international format (+44 or 44)
            if stripped.startswith('+44'):
                # Convert +447xxxxxxxxx to 07xxxxxxxxx, +441xxxxxxxxx to 01xxxxxxxxx, etc.
                uk_number = '0' + stripped[3:]  # Remove +44, add 0
                return uk_number
            elif stripped.startswith('44') and len(stripped) >= 12:
                # Convert 447xxxxxxxxx to 07xxxxxxxxx, 441xxxxxxxxx to 01xxxxxxxxx, etc.
                uk_number = '0' + stripped[2:]  # Remove 44, add 0
                return uk_number
            
            # Normalize leading zero for UK numbers
            # Mobile numbers: 07xxx (10 digits starting with 7)
            # Landline numbers: 01xxx, 02xxx, 03xxx (10 digits starting with 1, 2, or 3)
            if len(stripped) == 10 and stripped[0] in '1237':
                stripped = '0' + stripped
            return stripped
        
        # Handle integer phone numbers (from Google Sheets numeric data)
        if isinstance(value, int):
            phone_str = str(value)
            
            # Handle international format (447xxxxxxxxx -> 07xxxxxxxxx)
            if len(phone_str) >= 12 and phone_str.startswith('44'):
                uk_number = '0' + phone_str[2:]  # Remove 44, add 0
                return uk_number
            
            # For UK numbers that lost leading zero, add it back
            # Mobile numbers: 07xxx (10 digits starting with 7)
            # Landline numbers: 01xxx, 02xxx, 03xxx (10 digits starting with 1, 2, or 3)
            if len(phone_str) == 10 and phone_str[0] in '1237':
                phone_str = '0' + phone_str
            return phone_str
        
        # Convert other types to string and apply same normalization
        phone_str = str(value)
        
        # Handle international format (447xxxxxxxxx -> 07xxxxxxxxx)
        if len(phone_str) >= 12 and phone_str.startswith('44'):
            uk_number = '0' + phone_str[2:]  # Remove 44, add 0
            return uk_number
        
        # For UK numbers that lost leading zero, add it back
        # Mobile numbers: 07xxx (10 digits starting with 7)
        # Landline numbers: 01xxx, 02xxx, 03xxx (10 digits starting with 1, 2, or 3)
        if len(phone_str) == 10 and phone_str[0] in '1237':
            phone_str = '0' + phone_str
        return phone_str
    
    def _booking_to_dict(self, event: Event, booking: Booking) -> Dict[str, Any]:
        """Convert booking to normalized dictionary matching exact Google Sheets export format."""
        # Format phone as string to match Google Sheets export formatting
        phone_formatted = f"'{booking.phone}" if booking.phone else ""
        
        return {
            'Event_Date': event.date,
            'Event_ID': event.event_id,
            'Location': event.location,
            'Event_DateTime_Start': event.start_time,  # Keep as time object to match Excel
            'Event_DateTime_End': event.end_time,      # Keep as time object to match Excel  
            'Booking_Status': booking.booking_status,
            'Booking_ID': booking.booking_id,
            'Customer_Name': booking.customer_name,
            'Ticket_Count': booking.tickets,
            'Address': booking.address,
            'Email': booking.email,
            'Phone': phone_formatted,
            'Booking_DateTime': booking.booking_date,  # Keep as datetime object to match Excel
            'Paid_Status': booking.paid_status,
            'Child_Name': None,  # Booking-level record
        }
    
    def _child_to_dict(self, event: Event, booking: Booking, child: Child) -> Dict[str, Any]:
        """Convert child to normalized dictionary matching exact Google Sheets export format."""
        record = self._booking_to_dict(event, booking)
        record.update({
            'Child_Name': child.name,
            'Child_DoB': child.date_of_birth,  # Keep as date object to match Google Sheets
            'Special_Requirements': child.special_requirements,
            'Check_In_Time': child.check_in_time,
        })
        
        # Add attendee data fields with same formatting as Google Sheets export
        if child.attendee_data:
            for key, value in child.attendee_data.items():
                # Format emergency contact details as string to prevent phone number conversion
                if key == "Emergency contact details (name and phone number)" and value:
                    record[key] = f"'{value}"
                else:
                    record[key] = value
        
        return record
    
    def _log_change_summary(self, changes: List[ChangeRecord]) -> None:
        """Log a summary of detected changes."""
        if not changes:
            logger.info("No changes detected between extracts")
            return
        
        change_counts = {change_type: 0 for change_type in ChangeType}
        for change in changes:
            change_counts[change.change_type] += 1
        
        logger.info("Change summary:")
        for change_type, count in change_counts.items():
            if count > 0:
                logger.info(f"  {change_type.value}: {count} records")
    
    def export_changes_to_dataframe(self, changes: List[ChangeRecord]) -> pd.DataFrame:
        """
        Export changes to a pandas DataFrame for Google Sheets export.
        
        Args:
            changes: List of change records
            
        Returns:
            DataFrame with change details
        """
        if not changes:
            return pd.DataFrame()
        
        rows = []
        
        for change in changes:
            base_row = {
                'Timestamp': change.timestamp.isoformat(),
                'Change Type': change.change_type.value,
                'Event ID': change.record_key.event_id,
                'Booking ID': change.record_key.booking_id,
                'Child Name': change.record_key.child_name,
                'Record Type': 'Child' if change.record_key.child_name else 'Booking',
            }
            
            if change.field_changes and self.enable_field_level_tracking:
                # Create one row per field change
                for field_name, (old_value, new_value) in change.field_changes.items():
                    row = base_row.copy()
                    row.update({
                        'Field Name': field_name,
                        'Old Value': str(old_value) if old_value is not None else '',
                        'New Value': str(new_value) if new_value is not None else '',
                    })
                    rows.append(row)
            else:
                # Single row for the change
                base_row.update({
                    'Field Name': '',
                    'Old Value': '',
                    'New Value': '',
                })
                rows.append(base_row)
        
        return pd.DataFrame(rows)