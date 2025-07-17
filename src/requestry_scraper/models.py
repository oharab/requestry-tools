"""Data models for the Requestry scraper."""
from dataclasses import dataclass
from typing import Optional


@dataclass
class ChildRecord:
    """Represents a single row in the final Excel output."""
    event_date: Optional[str] = None
    event_id: Optional[str] = None
    event_name: Optional[str] = None
    booking_status: Optional[str] = None
    booking_id: Optional[str] = None
    customer_name: Optional[str] = None
    address: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    booking_datetime: Optional[str] = None
    paid_status: Optional[str] = None
    child_name: Optional[str] = None
    child_dob: Optional[str] = None
    special_requirements: Optional[str] = None
    check_in_time: Optional[str] = None
    free_school_meals: Optional[str] = None
    free_school_meals_code: Optional[str] = None
    benefit_description: Optional[str] = None
    school_type: Optional[str] = None
    emergency_contact: Optional[str] = None
    medical_needs: Optional[str] = None
    doctor_details: Optional[str] = None
    dietary_requirements: Optional[str] = None
    authorized_collection: Optional[str] = None
    special_educational_needs: Optional[str] = None
    allergy_details: Optional[str] = None
    declaration_status: Optional[str] = None 