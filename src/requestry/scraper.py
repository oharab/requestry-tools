from __future__ import annotations

from typing import TYPE_CHECKING, Any

from loguru import logger

from .config import BOOKING_DETAILS_URL, EVENT_BOOKING_URL, EVENTS_URL
from .parser import (
    has_next_page,
    parse_booking_details,
    parse_bookings,
    parse_event_details,
    parse_events,
)

if TYPE_CHECKING:
    from .models import Event
    from .services import ScraperService


def run_scraper(service: ScraperService) -> list[Event]:
    """
    Runs the entire web scraping process.

    Args:
        service: The ScraperService to use for requests.

    Returns:
        A list of fully populated Event objects.
    """
    logger.info("Starting scraper.")
    service.login()

    events = _get_all_events(service)

    for event in events:
        logger.info(f"Processing event: {event.event_id} - {event.name}")
        event_booking_url = f"{EVENT_BOOKING_URL}/{event.event_id}"
        soup = service.get_page(event_booking_url)

        parse_event_details(soup, event)
        logger.info(f"  Event details parsed: Location='{event.location}', Time='{event.start_time}-{event.end_time}'")

        booking_stati = ["Confirmed", "Pending", "Cancelled", "Waiting List"]
        for status in booking_stati:
            logger.info(f"  Fetching {status} bookings...")
            # Re-fetch or re-parse if necessary for each tab state
            # The site might use JS to switch tabs, but let's assume simple GETs work or parsing the same soup is enough.
            # The current parser is designed to find the right tab content from a single soup object.
            for booking in parse_bookings(soup, status):
                logger.info(f"    Processing booking: {booking.booking_id}")
                booking_details_url = f"{BOOKING_DETAILS_URL}/{booking.booking_id}"
                booking_soup = service.get_page(booking_details_url)
                parse_booking_details(booking_soup, booking)
                event.bookings.append(booking)
    
    logger.info("Scraping complete.")
    return events


def _get_all_events(service: ScraperService) -> list[Event]:
    """
    Retrieves all events, handling pagination.

    Args:
        service: The ScraperService to use for requests.

    Returns:
        A list of all Event objects found.
    """
    events = []
    page_num = 1
    logger.info("Fetching all events. This may take a while...")
    while True:
        logger.info(f"Fetching events from page {page_num}...")
        params: dict[str, Any] = {"Page": page_num} if page_num > 1 else {}
        soup = service.get_page(EVENTS_URL, params=params)
        
        page_events = list(parse_events(soup))
        if not page_events:
            logger.info(f"No events found on page {page_num}. Ending event collection.")
            break
        
        events.extend(page_events)

        if has_next_page(soup):
            page_num += 1
        else:
            logger.info("No more pages of events found.")
            break
            
    logger.info(f"Found a total of {len(events)} events across all pages.")
    return events
