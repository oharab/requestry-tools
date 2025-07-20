"""
Data diff tracking module for identifying changes between extracts.

This module implements Change Data Capture (CDC) functionality to track
differences between successive data extracts, following ETL best practices.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd
from loguru import logger

from .models import Booking, Child, Event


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
                # Add booking-level INSERT
                booking_key = RecordKey(event.event_id, booking.booking_id)
                changes.append(ChangeRecord(booking_key, ChangeType.INSERT, timestamp))
                
                # Add child-level INSERTs
                for child in booking.children:
                    if child.name:
                        child_key = RecordKey(event.event_id, booking.booking_id, child.name)
                        changes.append(ChangeRecord(child_key, ChangeType.INSERT, timestamp))
        
        return changes
    
    def _load_previous_data(self, file_path: Path) -> Dict[RecordKey, Dict[str, Any]]:
        """
        Load and normalize previous extract data.
        
        Args:
            file_path: Path to previous Excel/CSV file
            
        Returns:
            Normalized data keyed by RecordKey
        """
        logger.debug(f"Loading previous data from {file_path}")
        
        try:
            # Try to load as Excel first
            if file_path.suffix.lower() == '.xlsx':
                df = pd.read_excel(file_path, sheet_name=0)  # First sheet
            else:
                df = pd.read_csv(file_path)
                
            return self._normalize_dataframe_to_records(df)
            
        except Exception as e:
            logger.error(f"Failed to load previous data from {file_path}: {e}")
            return {}
    
    def _normalize_current_data(self, events: List[Event]) -> Dict[RecordKey, Dict[str, Any]]:
        """
        Normalize current extract data to standard format.
        
        Args:
            events: Current event data
            
        Returns:
            Normalized data keyed by RecordKey
        """
        records = {}
        
        for event in events:
            for booking in event.bookings:
                # Booking-level record
                booking_key = RecordKey(event.event_id, booking.booking_id)
                records[booking_key] = self._booking_to_dict(event, booking)
                
                # Child-level records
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
            # Extract key components
            event_id = int(row.get('Event ID', 0))
            booking_id = int(row.get('Booking ID', 0))
            child_name = row.get('Child Name') if pd.notna(row.get('Child Name')) else None
            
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
        
        # Detect INSERTs (in current but not in previous)
        for key in current_keys - previous_keys:
            changes.append(ChangeRecord(key, ChangeType.INSERT, timestamp))
        
        # Detect DELETEs (in previous but not in current)
        for key in previous_keys - current_keys:
            changes.append(ChangeRecord(key, ChangeType.DELETE, timestamp))
        
        # Detect UPDATEs (in both, but with differences)
        for key in current_keys & previous_keys:
            change_record = self._compare_records(key, current[key], previous[key], timestamp)
            if change_record:
                changes.append(change_record)
        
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
        
        for field_name in all_fields:
            current_value = current_record.get(field_name)
            previous_value = previous_record.get(field_name)
            
            # Normalize values for comparison
            current_normalized = self._normalize_value(current_value)
            previous_normalized = self._normalize_value(previous_value)
            
            if current_normalized != previous_normalized:
                if self.enable_field_level_tracking:
                    field_changes[field_name] = (previous_value, current_value)
        
        if field_changes:
            change_record = ChangeRecord(key, ChangeType.UPDATE, timestamp)
            change_record.field_changes = field_changes
            return change_record
        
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
        
        # Convert timestamps to string for comparison
        if isinstance(value, datetime):
            return value.isoformat()
        
        # Strip whitespace from strings
        if isinstance(value, str):
            return value.strip()
        
        return value
    
    def _booking_to_dict(self, event: Event, booking: Booking) -> Dict[str, Any]:
        """Convert booking to normalized dictionary."""
        return {
            'Event ID': event.event_id,
            'Event Name': event.name,
            'Event Date': event.date,
            'Event Location': event.location,
            'Booking ID': booking.booking_id,
            'Customer Name': booking.customer_name,
            'Tickets': booking.tickets,
            'Address': booking.address,
            'Email': booking.email,
            'Phone': booking.phone,
            'Booking Date': booking.booking_date.isoformat() if booking.booking_date else None,
            'Booking Status': booking.booking_status,
            'Paid Status': booking.paid_status,
            'Child Count': len(booking.children),
            'Child Name': None,  # Booking-level record
        }
    
    def _child_to_dict(self, event: Event, booking: Booking, child: Child) -> Dict[str, Any]:
        """Convert child to normalized dictionary."""
        record = self._booking_to_dict(event, booking)
        record.update({
            'Child Name': child.name,
            'Child DOB': child.date_of_birth.isoformat() if child.date_of_birth else None,
            'Child Gender': child.gender,
            'Medical Conditions': child.medical_conditions,
            'Special Requirements': child.special_requirements,
            'Check In Time': child.check_in_time,
        })
        
        # Add attendee data fields
        for key, value in child.attendee_data.items():
            record[f'Attendee_{key}'] = value
        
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
        Export changes to a pandas DataFrame for Excel/CSV export.
        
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