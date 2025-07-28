from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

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
    from .services import AsyncScraperService, ScraperService

# Get logger for this module
logger = logging.getLogger(__name__)


def run_scraper(service: ScraperService, event_id: int | None = None) -> list[Event]:
    """
    Runs the entire web scraping process.

    Args:
        service: The ScraperService to use for requests.
        event_id: Optional specific event ID to process. If None, processes all events.

    Returns:
        A list of fully populated Event objects.
    """
    logger.info("Starting scraper.")
    service.login()

    if event_id is not None:
        logger.info(f"Processing single event ID: {event_id}")
        events = _get_single_event(service, event_id)
    else:
        logger.info("Processing all events")
        events = _get_all_events(service)

    for event in events:
        logger.info(f"Processing event: {event.event_id} - {event.name}")
        event_booking_url = f"{EVENT_BOOKING_URL}/{event.event_id}"
        soup = service.get_page(event_booking_url)

        parse_event_details(soup, event)
        logger.info(f"  Event details parsed: Location='{event.location}', Venue='{event.venue}', Time='{event.start_time}-{event.end_time}'")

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


def _get_single_event(service: ScraperService, event_id: int) -> list[Event]:
    """
    Retrieves a single event by its ID.

    Args:
        service: The ScraperService to use for requests.
        event_id: The ID of the event to retrieve.

    Returns:
        A list containing the single Event object, or empty list if not found.
    """
    from .models import Event
    
    logger.info(f"Fetching single event with ID: {event_id}")
    
    # Create a minimal Event object with the provided ID
    # The event details will be populated when processing the event
    event = Event(event_id=event_id)
    
    # Verify the event exists by trying to fetch its booking page
    try:
        event_booking_url = f"{EVENT_BOOKING_URL}/{event_id}"
        soup = service.get_page(event_booking_url)
        
        # Parse basic event details from the booking page
        from .parser import parse_event_details
        parse_event_details(soup, event)
        
        logger.info(f"Successfully found event: {event.name}")
        return [event]
    except Exception as e:
        logger.error(f"Failed to fetch event {event_id}: {e}")
        return []


# Async versions of the scraper functions
async def run_scraper_async(service: AsyncScraperService, event_id: int | None = None) -> list[Event]:
    """
    Runs the entire web scraping process asynchronously.

    Args:
        service: The AsyncScraperService to use for requests.
        event_id: Optional specific event ID to process. If None, processes all events.

    Returns:
        A list of fully populated Event objects.
    """
    logger.info(f"Starting async scraper with {service.max_concurrent_requests} concurrent workers.")
    await service.login()

    if event_id is not None:
        logger.info(f"Processing single event ID: {event_id}")
        events = await _get_single_event_async(service, event_id)
    else:
        logger.info("Processing all events")
        events = await _get_all_events_async(service)

    # Process events and their bookings concurrently
    await _process_events_async(service, events)
    
    logger.info("Async scraping complete.")
    return events


async def _get_all_events_async(service: AsyncScraperService) -> list[Event]:
    """
    Retrieves all events asynchronously, handling pagination.

    Args:
        service: The AsyncScraperService to use for requests.

    Returns:
        A list of all Event objects found.
    """
    events = []
    page_num = 1
    logger.info("Fetching all events. This may take a while...")
    
    while True:
        logger.info(f"Fetching events from page {page_num}...")
        params: dict[str, Any] = {"Page": page_num} if page_num > 1 else {}
        soup = await service.get_page(EVENTS_URL, params=params)
        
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


async def _get_single_event_async(service: AsyncScraperService, event_id: int) -> list[Event]:
    """
    Retrieves a single event by its ID asynchronously.

    Args:
        service: The AsyncScraperService to use for requests.
        event_id: The ID of the event to retrieve.

    Returns:
        A list containing the single Event object, or empty list if not found.
    """
    from .models import Event
    
    logger.info(f"Fetching single event with ID: {event_id}")
    
    # Create a minimal Event object with the provided ID
    event = Event(event_id=event_id)
    
    # Verify the event exists by trying to fetch its booking page
    try:
        event_booking_url = f"{EVENT_BOOKING_URL}/{event_id}"
        soup = await service.get_page(event_booking_url)
        
        # Parse basic event details from the booking page
        parse_event_details(soup, event)
        
        logger.info(f"Successfully found event: {event.name}")
        return [event]
    except Exception as e:
        logger.error(f"Failed to fetch event {event_id}: {e}")
        return []


async def _process_events_async(service: AsyncScraperService, events: list[Event]) -> None:
    """
    Process all events and their bookings concurrently.
    
    Args:
        service: The AsyncScraperService to use for requests.
        events: List of events to process.
    """
    logger.info(f"Processing {len(events)} events concurrently...")
    
    # Process all events concurrently
    tasks = [_process_single_event_async(service, event) for event in events]
    await asyncio.gather(*tasks)


async def _process_single_event_async(service: AsyncScraperService, event: Event) -> None:
    """
    Process a single event and all its bookings asynchronously.
    
    Args:
        service: The AsyncScraperService to use for requests.
        event: The event to process.
    """
    logger.info(f"Processing event: {event.event_id} - {event.name}")
    
    # Fetch event details
    event_booking_url = f"{EVENT_BOOKING_URL}/{event.event_id}"
    soup = await service.get_page(event_booking_url)

    parse_event_details(soup, event)
    logger.info(f"  Event details parsed: Location='{event.location}', Venue='{event.venue}', Time='{event.start_time}-{event.end_time}'")

    # Collect all bookings from all statuses
    all_bookings = []
    booking_stati = ["Confirmed", "Pending", "Cancelled", "Waiting List"]
    
    for status in booking_stati:
        logger.info(f"  Fetching {status} bookings...")
        bookings = list(parse_bookings(soup, status))
        all_bookings.extend(bookings)
        logger.info(f"    Found {len(bookings)} {status} bookings")
    
    # Process all bookings concurrently
    if all_bookings:
        logger.info(f"  Processing {len(all_bookings)} bookings concurrently...")
        tasks = [_process_single_booking_async(service, booking) for booking in all_bookings]
        await asyncio.gather(*tasks)
        
        # Add processed bookings to event
        event.bookings.extend(all_bookings)
        logger.info(f"  Completed processing {len(all_bookings)} bookings for event {event.event_id}")
    else:
        logger.info(f"  No bookings found for event {event.event_id}")


async def _process_single_booking_async(service: AsyncScraperService, booking: Any) -> None:
    """
    Process a single booking asynchronously.
    
    Args:
        service: The AsyncScraperService to use for requests.
        booking: The booking to process.
    """
    logger.debug(f"    Processing booking: {booking.booking_id}")
    
    try:
        booking_details_url = f"{BOOKING_DETAILS_URL}/{booking.booking_id}"
        booking_soup = await service.get_page(booking_details_url)
        parse_booking_details(booking_soup, booking)
        logger.debug(f"    Completed booking: {booking.booking_id}")
    except Exception as e:
        logger.error(f"    Failed to process booking {booking.booking_id}: {e}")
        # Continue processing other bookings even if one fails
