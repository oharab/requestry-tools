"""Tests for domain value objects."""

import pytest

from requestry.domain import (
    BookingId,
    DomainError,
    EventId,
    InvalidEventIdError,
    InvalidPhoneNumberError,
    PhoneNumber,
    RecordKey,
)


class TestEventId:
    """Tests for EventId value object."""
    
    def test_valid_event_id(self):
        """Test creating a valid event ID."""
        event_id = EventId(123)
        assert event_id.value == 123
        assert str(event_id) == "123"
        assert int(event_id) == 123
    
    def test_invalid_event_id_zero(self):
        """Test that zero event ID raises error."""
        with pytest.raises(InvalidEventIdError, match="Event ID must be positive"):
            EventId(0)
    
    def test_invalid_event_id_negative(self):
        """Test that negative event ID raises error."""
        with pytest.raises(InvalidEventIdError, match="Event ID must be positive"):
            EventId(-1)
    
    def test_event_id_immutable(self):
        """Test that EventId is immutable."""
        event_id = EventId(123)
        with pytest.raises(AttributeError):
            event_id.value = 456


class TestBookingId:
    """Tests for BookingId value object."""
    
    def test_valid_booking_id(self):
        """Test creating a valid booking ID."""
        booking_id = BookingId(456)
        assert booking_id.value == 456
        assert str(booking_id) == "456"
        assert int(booking_id) == 456
    
    def test_invalid_booking_id_zero(self):
        """Test that zero booking ID raises error."""
        with pytest.raises(DomainError, match="Booking ID must be positive"):
            BookingId(0)
    
    def test_invalid_booking_id_negative(self):
        """Test that negative booking ID raises error."""
        with pytest.raises(DomainError, match="Booking ID must be positive"):
            BookingId(-1)


class TestPhoneNumber:
    """Tests for PhoneNumber value object."""
    
    def test_empty_phone_number(self):
        """Test empty phone number normalization."""
        phone = PhoneNumber("")
        assert phone.value == ""
        assert not phone.is_valid
    
    def test_none_phone_number(self):
        """Test None phone number normalization."""
        phone = PhoneNumber("None")
        assert phone.value == ""
        assert not phone.is_valid
    
    def test_uk_phone_number(self):
        """Test UK phone number normalization."""
        phone = PhoneNumber("07450214749")
        assert phone.value == "07450214749"
        assert phone.is_valid
    
    def test_international_plus_44_format(self):
        """Test international +44 format normalization."""
        phone = PhoneNumber("+447450214749")
        assert phone.value == "07450214749"
        assert phone.is_valid
    
    def test_international_44_format(self):
        """Test international 44 format normalization."""
        phone = PhoneNumber("447450214749")
        assert phone.value == "07450214749"
        assert phone.is_valid
    
    def test_missing_leading_zero(self):
        """Test phone number with missing leading zero."""
        phone = PhoneNumber("7450214749")
        assert phone.value == "07450214749"
        assert phone.is_valid
    
    def test_numeric_phone_number(self):
        """Test numeric phone number from Excel/Sheets."""
        phone = PhoneNumber("7450214749.0")
        # Should handle float-like strings
        assert "7450214749" in phone.value
    
    def test_invalid_phone_format(self):
        """Test invalid phone number format."""
        phone = PhoneNumber("123")
        # Should not raise error but return original for compatibility
        assert phone.value == "123"
        assert not phone.is_valid
    
    def test_phone_number_with_spaces(self):
        """Test phone number with spaces and formatting."""
        phone = PhoneNumber("07450 214 749")
        assert phone.value == "07450214749"
        assert phone.is_valid
    
    def test_phone_number_immutable(self):
        """Test that PhoneNumber is immutable."""
        phone = PhoneNumber("07450214749")
        with pytest.raises(AttributeError):
            phone.value = "07999999999"


class TestRecordKey:
    """Tests for RecordKey composite key."""
    
    def test_record_key_with_child(self):
        """Test record key with child name."""
        event_id = EventId(123)
        booking_id = BookingId(456)
        key = RecordKey(event_id, booking_id, "John Doe")
        
        assert key.event_id == event_id
        assert key.booking_id == booking_id
        assert key.child_name == "John Doe"
        assert str(key) == "123_456_John Doe"
    
    def test_record_key_without_child(self):
        """Test record key without child name."""
        event_id = EventId(123)
        booking_id = BookingId(456)
        key = RecordKey(event_id, booking_id)
        
        assert key.event_id == event_id
        assert key.booking_id == booking_id
        assert key.child_name is None
        assert str(key) == "123_456"
    
    def test_record_key_equality(self):
        """Test record key equality and hashing."""
        event_id1 = EventId(123)
        booking_id1 = BookingId(456)
        key1 = RecordKey(event_id1, booking_id1, "John Doe")
        
        event_id2 = EventId(123)
        booking_id2 = BookingId(456)
        key2 = RecordKey(event_id2, booking_id2, "John Doe")
        
        assert key1 == key2
        assert hash(key1) == hash(key2)
    
    def test_record_key_to_dict(self):
        """Test record key serialization to dict."""
        event_id = EventId(123)
        booking_id = BookingId(456)
        key = RecordKey(event_id, booking_id, "John Doe")
        
        expected = {
            'event_id': 123,
            'booking_id': 456,
            'child_name': 'John Doe'
        }
        
        assert key.to_dict() == expected
    
    def test_record_key_immutable(self):
        """Test that RecordKey is immutable."""
        event_id = EventId(123)
        booking_id = BookingId(456)
        key = RecordKey(event_id, booking_id, "John Doe")
        
        with pytest.raises(AttributeError):
            key.event_id = EventId(789)