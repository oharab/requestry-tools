from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date as Date, datetime, time as Time

from .domain import PhoneNumber

@dataclass
class Child:
    """Represents a child's data extracted from a booking."""
    name: str | None = None
    date_of_birth: Date | None = None
    gender: str | None = None
    medical_conditions: str | None = None
    special_requirements: str | None = None
    check_in_time: str | None = None
    attendee_data: dict[str, str] = field(default_factory=dict)

@dataclass
class Booking:
    """Represents a single booking for an event."""
    booking_id: int
    customer_name: str | None = None
    tickets: int | None = None
    address: str | None = None
    email: str | None = None
    phone: str | None = None
    booking_date: datetime | None = None
    booking_status: str | None = None
    paid_status: str | None = None
    children: list[Child] = field(default_factory=list)
    
    @property
    def normalized_phone(self) -> PhoneNumber:
        """Get normalized phone number."""
        return PhoneNumber(self.phone or "")

@dataclass
class Event:
    """Represents an event with its associated bookings."""
    event_id: int
    name: str | None = None
    date: str | None = None
    location: str | None = None
    start_date: Date | None = None
    end_date: Date | None = None
    start_time: Time | None = None
    end_time: Time | None = None
    venue: str | None = None
    bookings: list[Booking] = field(default_factory=list)
