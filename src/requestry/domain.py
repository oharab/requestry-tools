"""Domain value objects and entities for the Requestry application."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


class DomainError(Exception):
    """Base exception for domain-related errors."""
    pass


class InvalidEventIdError(DomainError):
    """Raised when an event ID is invalid."""
    pass


class InvalidPhoneNumberError(DomainError):
    """Raised when a phone number cannot be normalized."""
    pass


@dataclass(frozen=True)
class EventId:
    """Value object for event IDs."""
    value: int
    
    def __post_init__(self) -> None:
        if self.value <= 0:
            raise InvalidEventIdError(f"Event ID must be positive, got: {self.value}")
    
    def __str__(self) -> str:
        return str(self.value)
    
    def __int__(self) -> int:
        return self.value


@dataclass(frozen=True)
class BookingId:
    """Value object for booking IDs."""
    value: int
    
    def __post_init__(self) -> None:
        if self.value <= 0:
            raise DomainError(f"Booking ID must be positive, got: {self.value}")
    
    def __str__(self) -> str:
        return str(self.value)
    
    def __int__(self) -> int:
        return self.value


@dataclass(frozen=True)
class PhoneNumber:
    """Value object for phone numbers with normalization."""
    value: str
    
    def __post_init__(self) -> None:
        object.__setattr__(self, 'value', self._normalize(self.value))
    
    def _normalize(self, phone: str) -> str:
        """Normalize phone number to UK format."""
        if not phone or phone.lower() in ('none', 'na', 'n/a', ''):
            return ''
        
        # Handle numeric values that might come from Excel/Sheets
        if isinstance(phone, (int, float)):
            phone = str(int(phone))
        
        # Clean the phone number
        clean_phone = re.sub(r'[^\d+]', '', str(phone))
        
        # Handle different international formats
        if clean_phone.startswith('+44'):
            clean_phone = clean_phone[3:]
        elif clean_phone.startswith('44') and len(clean_phone) > 10:
            clean_phone = clean_phone[2:]
        
        # Add leading zero for UK numbers if missing
        if clean_phone and not clean_phone.startswith('0') and len(clean_phone) >= 10:
            clean_phone = '0' + clean_phone
        
        # Validate UK phone number format
        if clean_phone and not re.match(r'^0[1-9]\d{8,9}$', clean_phone):
            # Don't raise error, just log and return original for compatibility
            return str(phone)
        
        return clean_phone
    
    def __str__(self) -> str:
        return self.value
    
    @property
    def is_valid(self) -> bool:
        """Check if the phone number is valid."""
        return bool(self.value and re.match(r'^0[1-9]\d{8,9}$', self.value))


@dataclass(frozen=True)
class RecordKey:
    """Composite key for uniquely identifying records."""
    event_id: EventId
    booking_id: BookingId
    child_name: str | None = None
    
    def __str__(self) -> str:
        if self.child_name:
            return f"{self.event_id}_{self.booking_id}_{self.child_name}"
        return f"{self.event_id}_{self.booking_id}"
    
    def __hash__(self) -> int:
        return hash((self.event_id.value, self.booking_id.value, self.child_name))
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'event_id': self.event_id.value,
            'booking_id': self.booking_id.value,
            'child_name': self.child_name
        }