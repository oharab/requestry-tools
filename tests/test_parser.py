"""
Tests for the BookingParser, rewritten for comprehensiveness and accuracy.
"""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING

import pytest
from bs4 import BeautifulSoup

# Assuming these models now handle type conversions (e.g., storing dates/times as objects)
from requestry.models import Booking, Child, Event 
from requestry.parser import (
    has_next_page,
    parse_booking_details,
    parse_bookings,
    parse_event_details,
    parse_events,
)

if TYPE_CHECKING:
    from _pytest.fixtures import FixtureRequest
    from pathlib import Path

@pytest.fixture
def project_root(request: FixtureRequest) -> Path:
    """Return the project root directory."""
    return request.config.rootpath

@pytest.fixture
def event_booking_index_soup(project_root: Path) -> BeautifulSoup:
    """Return a BeautifulSoup object for the event booking index page."""
    html_content = (project_root / "EventBooking_Index_48139.html").read_text(encoding="utf-8")
    return BeautifulSoup(html_content, "lxml")


@pytest.fixture
def event_booking_view_soup(project_root: Path) -> BeautifulSoup:
    """Return a BeautifulSoup object for the event booking view page."""
    html_content = (project_root / "EventBooking_View_108568.html").read_text(encoding="utf-8")
    return BeautifulSoup(html_content, "lxml")


@pytest.fixture
def events_page_soup(project_root: Path) -> BeautifulSoup:
    """Return a BeautifulSoup object for the main events listing page."""
    html_content = (project_root / "Event.html").read_text(encoding="utf-8")
    return BeautifulSoup(html_content, "lxml")


class TestEventParsing:
    """Tests focused on parsing the main event list and event details."""

    def test_parse_events_list(self, events_page_soup: BeautifulSoup) -> None:
        """Test parsing the list of all events."""
        events = list(parse_events(events_page_soup))
        assert len(events) == 10, "Should find all 10 events on the page"

        # Test a specific event from the list to ensure data is correct
        event_48139 = next((e for e in events if e.event_id == 48139), None)
        assert event_48139 is not None
        assert event_48139.name == "Barnsley Gymnastics"
        assert event_48139.date == "28/07/2025"
        assert event_48139.start_time.strftime("%H:%M") == "09:30"
        assert event_48139.end_time.strftime("%H:%M") == "13:30"
        

    def test_parse_event_details(self, event_booking_index_soup: BeautifulSoup) -> None:
        """
        Test parsing detailed information for a single event, including type conversion.
        """
        event = Event(event_id=48139)
        parse_event_details(event_booking_index_soup, event)

        assert event.name == "Barnsley Gymnastics"
        assert event.venue == "Barnsley Gymnastics"
        # Test that dates and times are correctly converted to datetime objects
        assert event.start_date == datetime.date(2025, 7, 28)
        assert event.end_date == datetime.date(2025, 7, 28)
        assert event.start_time == datetime.time(9, 30)
        assert event.end_time == datetime.time(13, 30)

    def test_has_next_page(self, events_page_soup: BeautifulSoup, event_booking_index_soup: BeautifulSoup) -> None:
        """Test the detection of a 'Next' page link."""
        # The main events page has a next page link
        assert has_next_page(events_page_soup) is True, "Should detect a next page link when present"
        # The booking index page for a specific event does not
        assert has_next_page(event_booking_index_soup) is False, "Should not detect a next page link when it's absent"

    def test_parse_events_with_empty_soup(self) -> None:
        """Test parsing events with an empty BeautifulSoup object."""
        empty_soup = BeautifulSoup("", "lxml")
        events = list(parse_events(empty_soup))
        assert len(events) == 0, "Should return empty list for empty soup"

    def test_parse_events_with_no_table(self) -> None:
        """Test parsing events when no table is found."""
        soup = BeautifulSoup("<html><body><p>No table here</p></body></html>", "lxml")
        events = list(parse_events(soup))
        assert len(events) == 0, "Should return empty list when no table is found"


class TestBookingParsing:
    """Tests focused on parsing booking lists and detailed booking information."""

    @pytest.mark.parametrize(
        "status, expected_count, expected_first_id",
        [
            ("Confirmed", 22, 108568),
            ("Pending", 1, 108921),
            ("Cancelled", 4, 108535),
            ("Waiting List", 0, None),
        ],
    )
    def test_parse_bookings_by_status(
        self, event_booking_index_soup: BeautifulSoup, status: str, expected_count: int, expected_first_id: int | None
    ) -> None:
        """Test parsing bookings for all statuses, using parameterization."""
        bookings = list(parse_bookings(event_booking_index_soup, status))
        assert len(bookings) == expected_count
        if expected_count > 0:
            assert bookings[0].booking_id == expected_first_id
            assert bookings[0].booking_status == status

    def test_parse_specific_booking_from_list(self, event_booking_index_soup: BeautifulSoup) -> None:
        """
        Test that the parser correctly extracts details for a specific booking
        within the list, not just the first one.
        """
        bookings = list(parse_bookings(event_booking_index_soup, "Confirmed"))
        
        # Find a specific booking by its ID
        target_booking = next((b for b in bookings if b.booking_id == 106516), None)
        
        assert target_booking is not None, "Should find booking with ID 106516"
        assert target_booking.customer_name == "Miss Nichole Taylor"
        assert target_booking.booking_status == "Confirmed"

    def test_parse_full_booking_and_child_details(self, event_booking_view_soup: BeautifulSoup) -> None:
        """
        Test parsing all details from the booking view page, including
        comprehensive child details and data type conversions.
        """
        booking = Booking(booking_id=108568)
        parse_booking_details(event_booking_view_soup, booking)

        # Assert booking-level details
        assert booking.paid_status == ""  # The paid status is empty in the HTML
        assert len(booking.children) == 1

        # Assert detailed child information
        child = booking.children[0]
        assert isinstance(child, Child)
        assert child.name == "Shehzaad"
        assert child.date_of_birth == datetime.date(2017, 4, 15)
        assert child.medical_conditions == "None"

    def test_parse_bookings_with_invalid_status(self, event_booking_index_soup: BeautifulSoup) -> None:
        """Test parsing bookings with an invalid status."""
        bookings = list(parse_bookings(event_booking_index_soup, "InvalidStatus"))
        assert len(bookings) == 0, "Should return empty list for invalid status"

    def test_parse_bookings_with_empty_soup(self) -> None:
        """Test parsing bookings with an empty BeautifulSoup object."""
        empty_soup = BeautifulSoup("", "lxml")
        bookings = list(parse_bookings(empty_soup, "Confirmed"))
        assert len(bookings) == 0, "Should return empty list for empty soup"

    def test_parse_booking_details_with_empty_soup(self) -> None:
        """Test parsing booking details with an empty BeautifulSoup object."""
        empty_soup = BeautifulSoup("", "lxml")
        booking = Booking(booking_id=123)
        parse_booking_details(empty_soup, booking)
        assert booking.paid_status == ""
        assert len(booking.children) == 0

    def test_parse_booking_details_with_no_tables(self) -> None:
        """Test parsing booking details when no tables are found."""
        soup = BeautifulSoup("<html><body><p>No tables here</p></body></html>", "lxml")
        booking = Booking(booking_id=123)
        parse_booking_details(soup, booking)
        assert booking.paid_status == ""
        assert len(booking.children) == 0
