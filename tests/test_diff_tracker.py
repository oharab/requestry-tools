"""
Tests for the diff tracking functionality.
"""

from __future__ import annotations

import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd
import pytest

from requestry.diff_tracker import ChangeType, DataDiffTracker, RecordKey
from requestry.models import Booking, Child, Event

if TYPE_CHECKING:
    from _pytest.fixtures import FixtureRequest


@pytest.fixture
def sample_events() -> list[Event]:
    """Create sample events for testing."""
    child1 = Child(
        name="Alice Smith",
        date_of_birth=date(2015, 5, 10),
        gender="Female",
        medical_conditions="None",
        special_requirements="Vegetarian",
        check_in_time="09:00",
        attendee_data={"Emergency Contact": "Jane Smith", "Phone": "01234567890"}
    )
    
    child2 = Child(
        name="Bob Johnson",
        date_of_birth=date(2014, 8, 15),
        gender="Male",
        medical_conditions="Asthma",
        special_requirements="Inhaler required",
        check_in_time="09:15",
        attendee_data={"Emergency Contact": "John Johnson", "Phone": "09876543210"}
    )
    
    booking1 = Booking(
        booking_id=1001,
        customer_name="Jane Smith",
        tickets=2,
        address="123 Main St",
        email="jane@example.com",
        phone="01234567890",
        booking_date=datetime(2024, 1, 15, 10, 30),
        booking_status="Confirmed",
        paid_status="Paid",
        children=[child1, child2]
    )
    
    booking2 = Booking(
        booking_id=1002,
        customer_name="John Johnson",
        tickets=1,
        address="456 Oak Ave",
        email="john@example.com",
        phone="09876543210",
        booking_date=datetime(2024, 1, 16, 14, 20),
        booking_status="Pending",
        paid_status="Unpaid",
        children=[child2]
    )
    
    event = Event(
        event_id=101,
        name="Summer Camp 2024",
        date="01/07/2024",
        location="Community Center",
        start_date=date(2024, 7, 1),
        end_date=date(2024, 7, 5),
        venue="Community Center",
        bookings=[booking1, booking2]
    )
    
    return [event]


@pytest.fixture
def modified_events() -> list[Event]:
    """Create modified events for testing updates."""
    child1 = Child(
        name="Alice Smith",
        date_of_birth=date(2015, 5, 10),
        gender="Female",
        medical_conditions="None",
        special_requirements="Vegan",  # Changed from Vegetarian
        check_in_time="09:00",
        attendee_data={"Emergency Contact": "Jane Smith", "Phone": "01234567890"}
    )
    
    child2 = Child(
        name="Bob Johnson",
        date_of_birth=date(2014, 8, 15),
        gender="Male",
        medical_conditions="Asthma",
        special_requirements="Inhaler required",
        check_in_time="09:15",
        attendee_data={"Emergency Contact": "John Johnson", "Phone": "09876543210"}
    )
    
    # New child
    child3 = Child(
        name="Charlie Brown",
        date_of_birth=date(2016, 3, 20),
        gender="Male",
        medical_conditions="None",
        special_requirements="None",
        check_in_time="09:30",
        attendee_data={"Emergency Contact": "Lucy Brown", "Phone": "05555555555"}
    )
    
    booking1 = Booking(
        booking_id=1001,
        customer_name="Jane Smith",
        tickets=2,
        address="123 Main St",
        email="jane.smith@example.com",  # Email changed
        phone="01234567890",
        booking_date=datetime(2024, 1, 15, 10, 30),
        booking_status="Confirmed",
        paid_status="Paid",
        children=[child1, child2]
    )
    
    # New booking
    booking3 = Booking(
        booking_id=1003,
        customer_name="Lucy Brown",
        tickets=1,
        address="789 Pine St",
        email="lucy@example.com",
        phone="05555555555",
        booking_date=datetime(2024, 1, 17, 16, 45),
        booking_status="Confirmed",
        paid_status="Paid",
        children=[child3]
    )
    
    # Note: booking2 (1002) is removed
    
    event = Event(
        event_id=101,
        name="Summer Camp 2024",
        date="01/07/2024",
        location="Community Center",
        start_date=date(2024, 7, 1),
        end_date=date(2024, 7, 5),
        venue="Community Center",
        bookings=[booking1, booking3]
    )
    
    return [event]


class TestRecordKey:
    """Test the RecordKey functionality."""
    
    def test_record_key_creation(self):
        """Test creating record keys."""
        booking_key = RecordKey(101, 1001)
        child_key = RecordKey(101, 1001, "Alice Smith")
        
        assert booking_key.event_id == 101
        assert booking_key.booking_id == 1001
        assert booking_key.child_name is None
        
        assert child_key.event_id == 101
        assert child_key.booking_id == 1001
        assert child_key.child_name == "Alice Smith"
    
    def test_record_key_string_representation(self):
        """Test string representation of record keys."""
        booking_key = RecordKey(101, 1001)
        child_key = RecordKey(101, 1001, "Alice Smith")
        
        assert str(booking_key) == "Event:101/Booking:1001"
        assert str(child_key) == "Event:101/Booking:1001/Child:Alice Smith"
    
    def test_record_key_hashing(self):
        """Test that record keys can be used as dict keys."""
        key1 = RecordKey(101, 1001)
        key2 = RecordKey(101, 1001)
        key3 = RecordKey(101, 1001, "Alice")
        
        # Same keys should hash equally
        assert hash(key1) == hash(key2)
        assert key1 == key2
        
        # Different keys should hash differently
        assert hash(key1) != hash(key3)
        assert key1 != key3
        
        # Should work as dict keys
        test_dict = {key1: "booking", key3: "child"}
        assert test_dict[key1] == "booking"
        assert test_dict[key3] == "child"


class TestDataDiffTracker:
    """Test the DataDiffTracker functionality."""
    
    def test_diff_tracker_initialization(self):
        """Test diff tracker initialization."""
        tracker = DataDiffTracker()
        assert tracker.enable_field_level_tracking is True
        assert len(tracker.changes) == 0
        
        tracker_no_field_tracking = DataDiffTracker(enable_field_level_tracking=False)
        assert tracker_no_field_tracking.enable_field_level_tracking is False
    
    def test_normalize_current_data(self, sample_events):
        """Test normalization of current event data."""
        tracker = DataDiffTracker()
        normalized = tracker._normalize_current_data(sample_events)
        
        # Should have records for both bookings and all children
        expected_keys = {
            RecordKey(101, 1001),  # Booking 1001
            RecordKey(101, 1002),  # Booking 1002
            RecordKey(101, 1001, "Alice Smith"),  # Child in booking 1001
            RecordKey(101, 1001, "Bob Johnson"),  # Child in booking 1001
            RecordKey(101, 1002, "Bob Johnson"),  # Child in booking 1002
        }
        
        assert set(normalized.keys()) == expected_keys
        
        # Check booking record structure
        booking_record = normalized[RecordKey(101, 1001)]
        assert booking_record['Event ID'] == 101
        assert booking_record['Booking ID'] == 1001
        assert booking_record['Customer Name'] == "Jane Smith"
        assert booking_record['Child Name'] is None
        
        # Check child record structure
        child_record = normalized[RecordKey(101, 1001, "Alice Smith")]
        assert child_record['Event ID'] == 101
        assert child_record['Booking ID'] == 1001
        assert child_record['Child Name'] == "Alice Smith"
        assert child_record['Special Requirements'] == "Vegetarian"
    
    def test_create_insert_records(self, sample_events):
        """Test creating INSERT records for new data."""
        tracker = DataDiffTracker()
        changes = tracker._create_insert_records(sample_events)
        
        # Should have INSERT records for all bookings and children
        assert len(changes) == 5  # 2 bookings + 3 children
        
        # All changes should be INSERT type
        for change in changes:
            assert change.change_type == ChangeType.INSERT
            assert change.timestamp is not None
    
    def test_value_normalization(self):
        """Test value normalization for comparison."""
        tracker = DataDiffTracker()
        
        # Test None/NaN handling
        assert tracker._normalize_value(None) is None
        assert tracker._normalize_value(pd.NA) is None
        assert tracker._normalize_value("") is None
        
        # Test string normalization
        assert tracker._normalize_value("  test  ") == "test"
        assert tracker._normalize_value("normal") == "normal"
        
        # Test datetime normalization
        dt = datetime(2024, 1, 15, 10, 30)
        assert tracker._normalize_value(dt) == "2024-01-15T10:30:00"
    
    def test_compare_extracts_no_previous(self, sample_events):
        """Test comparison when no previous extract exists."""
        tracker = DataDiffTracker()
        
        with tempfile.TemporaryDirectory() as temp_dir:
            non_existent_file = Path(temp_dir) / "non_existent.xlsx"
            changes = tracker.compare_extracts(sample_events, non_existent_file)
            
            # Should create INSERT records for all data
            assert len(changes) == 5  # 2 bookings + 3 children
            for change in changes:
                assert change.change_type == ChangeType.INSERT
    
    def test_compare_extracts_with_changes(self, sample_events, modified_events):
        """Test comparison with actual changes."""
        tracker = DataDiffTracker()
        
        # Create a temporary Excel file with original data
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_file = Path(temp_dir) / "previous.xlsx"
            
            # Create DataFrame from original events
            original_normalized = tracker._normalize_current_data(sample_events)
            original_df = tracker.export_changes_to_dataframe([])  # Empty changes for structure
            
            # Create a proper DataFrame with the original data
            records = []
            for key, record in original_normalized.items():
                records.append(record)
            
            original_df = pd.DataFrame(records)
            original_df.to_excel(temp_file, index=False)
            
            # Compare with modified events
            changes = tracker.compare_extracts(modified_events, temp_file)
            
            # Verify we detected changes
            assert len(changes) > 0
            
            # Check for expected change types
            change_types = {change.change_type for change in changes}
            assert ChangeType.INSERT in change_types  # New booking/child
            assert ChangeType.DELETE in change_types  # Removed booking/child
            assert ChangeType.UPDATE in change_types  # Modified email/requirements
    
    def test_field_level_tracking(self, sample_events, modified_events):
        """Test field-level change tracking."""
        tracker = DataDiffTracker(enable_field_level_tracking=True)
        
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_file = Path(temp_dir) / "previous.xlsx"
            
            # Export original data
            original_normalized = tracker._normalize_current_data(sample_events)
            records = [record for record in original_normalized.values()]
            original_df = pd.DataFrame(records)
            original_df.to_excel(temp_file, index=False)
            
            # Compare with modified data
            changes = tracker.compare_extracts(modified_events, temp_file)
            
            # Find the UPDATE changes and check field details
            update_changes = [c for c in changes if c.change_type == ChangeType.UPDATE]
            assert len(update_changes) > 0
            
            # Check that field changes are tracked
            for change in update_changes:
                if change.field_changes:
                    assert len(change.field_changes) > 0
                    # Each field change should have old and new values
                    for field_name, (old_val, new_val) in change.field_changes.items():
                        assert old_val != new_val
    
    def test_export_changes_to_dataframe(self, sample_events):
        """Test exporting changes to DataFrame."""
        tracker = DataDiffTracker()
        changes = tracker._create_insert_records(sample_events)
        
        df = tracker.export_changes_to_dataframe(changes)
        
        assert not df.empty
        assert len(df) == len(changes)
        
        # Check required columns
        required_columns = [
            'Timestamp', 'Change Type', 'Event ID', 'Booking ID', 
            'Child Name', 'Record Type'
        ]
        for col in required_columns:
            assert col in df.columns
        
        # Check data types and values
        assert all(df['Change Type'] == 'INSERT')
        assert all(df['Event ID'] == 101)
        assert df['Record Type'].isin(['Booking', 'Child']).all()
    
    def test_export_changes_empty(self):
        """Test exporting empty changes list."""
        tracker = DataDiffTracker()
        df = tracker.export_changes_to_dataframe([])
        
        assert df.empty
        assert len(df) == 0


class TestIntegration:
    """Integration tests for the complete diff tracking workflow."""
    
    def test_complete_workflow(self, sample_events, modified_events):
        """Test the complete diff tracking workflow."""
        tracker = DataDiffTracker(enable_field_level_tracking=True)
        
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_file = Path(temp_dir) / "test_extract.xlsx"
            
            # First run - no previous data
            changes1 = tracker.compare_extracts(sample_events, temp_file)
            assert len(changes1) == 5  # All INSERTs
            
            # Export first run
            original_normalized = tracker._normalize_current_data(sample_events)
            records = [record for record in original_normalized.values()]
            df1 = pd.DataFrame(records)
            df1.to_excel(temp_file, index=False)
            
            # Second run - with changes
            changes2 = tracker.compare_extracts(modified_events, temp_file)
            
            # Verify we detected various types of changes
            change_types = {change.change_type for change in changes2}
            assert ChangeType.INSERT in change_types
            assert ChangeType.DELETE in change_types
            assert ChangeType.UPDATE in change_types
            
            # Export changes to DataFrame
            changes_df = tracker.export_changes_to_dataframe(changes2)
            assert not changes_df.empty
            assert len(changes_df) > 0
    
    def test_error_handling(self, sample_events):
        """Test error handling in diff tracking."""
        tracker = DataDiffTracker()
        
        with tempfile.TemporaryDirectory() as temp_dir:
            # Test with corrupted file
            corrupted_file = Path(temp_dir) / "corrupted.xlsx"
            corrupted_file.write_text("This is not an Excel file")
            
            # Should handle error gracefully
            changes = tracker.compare_extracts(sample_events, corrupted_file)
            # Should return empty list or handle the error
            assert isinstance(changes, list)