"""Tests for the BookingParser."""

import pytest
from typing import TYPE_CHECKING
from src.requestry_scraper.parser import BookingParser
from src.requestry_scraper.models import ChildRecord
from bs4 import BeautifulSoup

if TYPE_CHECKING:
    from _pytest.fixtures import FixtureRequest
    from _pytest.logging import LogCaptureFixture
    from _pytest.monkeypatch import MonkeyPatch
    from pytest_mock.plugin import MockerFixture

@pytest.fixture
def sample_booking_html() -> str:
    """Provides a sample HTML snippet for a booking page."""
    with open("tests/sample_booking.html", "r") as f:
        return f.read()

def test_parse_full_booking_page(sample_booking_html: str) -> None:
    """Tests the parsing of a full booking page."""
    records = BookingParser.parse_booking_page(sample_booking_html, "test-event-123")
    assert len(records) == 1
    record = records[0]
    assert isinstance(record, ChildRecord)
    assert record.event_id == "test-event-123"
    assert record.booking_id == "12345"
    assert record.customer_name == "John Doe"
    assert record.child_name == "Jane Doe"
    assert record.free_school_meals == "Yes"
    assert record.emergency_contact == "Parent: 01234567890"

def test_extract_span_pairs() -> None:
    """Tests the span pair extraction logic."""
    html = """
    <span>Question 1:</span><span style="color:darkblue">Answer 1</span><br/>
    <span>Question 2:</span><span style="color:darkblue">Answer 2</span>
    """
    soup = BeautifulSoup(html, "lxml")
    data = BookingParser._extract_span_pairs(soup)
    assert len(data) == 2
    assert data["Question 1"] == "Answer 1"
    assert data["Question 2"] == "Answer 2" 