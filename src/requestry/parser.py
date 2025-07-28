from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Generator

from bs4 import BeautifulSoup, Tag

from .datetime_parser import DateTimeParser
from .domain import EventId, BookingId
from .exceptions import EventParsingError, BookingParsingError, ChildParsingError
from .models import Booking, Child, Event
from .parser_config import DEFAULT_PARSER_CONFIG

# Get logger for this module
logger = logging.getLogger(__name__)

# Use configuration instance for constants
config = DEFAULT_PARSER_CONFIG

def parse_events(soup: BeautifulSoup) -> Generator[Event, Any, None]:
    """
    Parses the events page and yields Event objects.

    Args:
        soup: The BeautifulSoup object of the events page.

    Yields:
        Event objects.
        
    Raises:
        EventParsingError: If critical parsing errors occur.
    """
    logger.debug("Starting to parse events from page")
    
    table = soup.find("table", class_="ui celled table striped table-fixed clickable")
    if not table or not isinstance(table, Tag):
        logger.debug("No events table found on page")
        return
    
    logger.debug("Found events table")

    tbody = table.find("tbody")
    if not tbody or not isinstance(tbody, Tag):
        logger.debug("No tbody found in events table")
        return

    rows = tbody.find_all("tr")
    logger.debug(f"Found {len(rows)} rows in events table")

    for row_index, row in enumerate(rows):
        logger.debug(f"Processing row {row_index + 1}")
        
        cells = row.find_all("td")
        logger.debug(f"Row has {len(cells)} cells")
        
        if len(cells) < config.MIN_EVENT_TABLE_CELLS:
            logger.debug(f"Skipping row {row_index + 1} - insufficient cells (need {config.MIN_EVENT_TABLE_CELLS}, got {len(cells)})")
            continue

        name_tag = cells[0].find("strong")
        name = name_tag.text.strip() if name_tag else ""
        logger.debug(f"Extracted event name: '{name}'")
        
        # Get the date cell content
        date_cell = cells[1]
        date_str = date_cell.get_text(separator="\n").strip()
        logger.debug(f"Raw date/time string: '{date_str}'")
        
        # Extract date and time from format "Monday, 28 July 2025\n09:30 to 13:30"
        date_part = ""
        
        # Split by newline to separate date and time
        if "\n" in date_str:
            parts = date_str.split("\n")
            date_part = parts[0].strip()
            time_part = parts[1].strip() if len(parts) > 1 else ""
            logger.debug(f"Split date/time - date: '{date_part}', time: '{time_part}'")
        else:
            date_part = date_str
            time_part = ""
            logger.debug(f"No time part found, using full string as date: '{date_part}'")
        
        # Parse the date part
        _, formatted_date = DateTimeParser.parse_date_string(date_part)
        logger.debug(f"Parsed date: '{formatted_date}'")
        
        # Parse the time part "09:30 to 13:30"
        start_time, end_time = DateTimeParser.parse_time_range(time_part)
        start_time_str = start_time.strftime("%H:%M") if start_time else ""
        end_time_str = end_time.strftime("%H:%M") if end_time else ""
        logger.debug(f"Parsed times - start: '{start_time_str}', end: '{end_time_str}'")

        bookings_link = cells[-1].find("a", href=lambda href: href and "EventBooking/Index" in href)
        if bookings_link and isinstance(bookings_link, Tag) and "href" in bookings_link.attrs:
            href = bookings_link["href"]
            # Handle case where href might be a list or string
            href_str = href[0] if isinstance(href, list) else href
            try:
                event_id_value = int(href_str.split("/")[-1])
                event_id = EventId(event_id_value)
                logger.debug(f"Found event ID: {event_id}")
                logger.debug(f"Creating Event object: ID={event_id}, name='{name}', date='{formatted_date}', start='{start_time_str}', end='{end_time_str}'")
                yield Event(event_id=event_id.value, name=name, date=formatted_date, start_time=start_time, end_time=end_time)
            except (ValueError, IndexError) as e:
                logger.error(f"Failed to extract event ID from href '{href_str}': {e}")
                raise EventParsingError(f"Invalid event ID in link: {href_str}") from e
        else:
            logger.debug(f"No bookings link found in row {row_index + 1} - skipping event")

def has_next_page(soup: BeautifulSoup) -> bool:
    """
    Checks if there is a next page on the events list.

    Args:
        soup: The BeautifulSoup object of the events page.

    Returns:
        True if there is a next page, False otherwise.
    """
    next_button = soup.find("a", class_="ui tiny button primary", string="Next")
    return next_button is not None

def parse_event_details(soup: BeautifulSoup, event: Event) -> None:
    """
    Parses the event details from the event booking index page.

    Args:
        soup: The BeautifulSoup object of the event booking index page.
        event: The event to update with the details.
    """
    logger.debug(f"Starting to parse event details for event ID: {event.event_id}")
    
    # Extract event name from header
    header = soup.find("h1", class_="ui header")
    if header:
        logger.debug("Found event header")
        name_span = header.find("span")
        if name_span and isinstance(name_span, Tag):
            name_text = name_span.get_text(strip=True)
            logger.debug(f"Raw header text: '{name_text}'")
            if "Bookings for " in name_text:
                event.name = name_text.replace("Bookings for ", "").strip()
                logger.debug(f"Extracted event name from header: '{event.name}'")
            else:
                logger.debug("Header text doesn't contain 'Bookings for' prefix")
        else:
            logger.debug("No span found in header")
    else:
        logger.debug("No event header found")
    
    details_container = soup.find("div", class_="ui grid stackable")
    if not details_container or not isinstance(details_container, Tag):
        logger.debug("No details container found")
        return
    
    logger.debug("Found details container")

    # Location
    location_header = details_container.find("h2", class_="ui sub header", string="Location")
    if location_header and location_header.parent:
        # Try next sibling first
        location = ""
        if location_header.next_sibling:
            sibling_text = str(location_header.next_sibling)
            location = sibling_text.strip()
        
        # If next sibling is empty, try parent text method
        if not location:
            parent_text = location_header.parent.get_text(strip=True)
            location = parent_text.replace("Location", "").strip()
        
        event.venue = location
        event.location = location  # Set both fields for compatibility
        logger.debug(f"Extracted venue/location: '{location}'")
    else:
        logger.debug("No location header found")

    # Date and Time
    datetime_header = details_container.find("h2", class_="ui sub header", string="Date and time")
    if datetime_header and datetime_header.parent:
        logger.debug("Found date and time header")
        datetime_span = datetime_header.parent.find("span", class_="ui-date")
        if datetime_span:
            datetime_text = datetime_span.get_text(separator="\n").strip()
            logger.debug(f"Raw datetime text: '{datetime_text}'")
            
            start_date, end_date, start_time, end_time = DateTimeParser.parse_datetime_content(datetime_text)
            
            if start_date:
                event.start_date = start_date
                # Also set the formatted date string for event.date
                event.date = start_date.strftime("%d/%m/%Y")
                logger.debug(f"Set start_date: {start_date}")
                logger.debug(f"Set event.date: {event.date}")
            if end_date:
                event.end_date = end_date
                logger.debug(f"Set end_date: {end_date}")
            if start_time:
                event.start_time = start_time
                logger.debug(f"Set start_time: {start_time}")
            if end_time:
                event.end_time = end_time
                logger.debug(f"Set end_time: {end_time}")
        else:
            logger.debug("No datetime span found")
    else:
        logger.debug("No date and time header found")
    
    logger.debug(f"Finished parsing event details. Final event: name='{event.name}', date='{event.date}', venue='{event.venue}', location='{event.location}', start_date={event.start_date}, start_time={event.start_time}")

def parse_bookings(soup: BeautifulSoup, status: str) -> Generator[Booking, Any, None]:
    """
    Parses the bookings from the event booking index page.

    Args:
        soup: The BeautifulSoup object of the event booking index page.
        status: The status of the bookings to parse.

    Yields:
        Booking objects.
    """
    logger.debug(f"Starting to parse bookings with status: '{status}'")
    
    tab_id_map = {
        "Confirmed": "Bookings",
        "Pending": "Pending-List",
        "Cancelled": "Cancelled-List",
        "Waiting List": "Wait-List",
    }
    tab_id = tab_id_map.get(status)
    if not tab_id:
        logger.debug(f"No tab ID mapping found for status: '{status}'. Available statuses: {list(tab_id_map.keys())}")
        return

    logger.debug(f"Looking for tab with ID: '{tab_id}'")
    tab_content = soup.find("div", class_="ui tab", attrs={"data-tab": tab_id})
    if not tab_content or not isinstance(tab_content, Tag):
        logger.warning(f"Could not find tab content for status: {status} (tab_id: {tab_id})")
        return
    
    logger.debug(f"Found tab content for status: '{status}'")
    table = tab_content.find("table", class_="ui celled table striped table-fixed clickable")
    if not table or not isinstance(table, Tag):
        logger.debug(f"No bookings table found in tab for status: '{status}'")
        return

    logger.debug(f"Found bookings table for status: '{status}'")
    tbody = table.find("tbody")
    if not tbody or not isinstance(tbody, Tag):
        logger.debug(f"No tbody found in bookings table for status: '{status}'")
        return

    rows = tbody.find_all("tr")
    logger.debug(f"Found {len(rows)} booking rows for status: '{status}'")

    for row_index, row in enumerate(rows):
        logger.debug(f"Processing booking row {row_index + 1} for status: '{status}'")
        
        cells = row.find_all("td")
        logger.debug(f"Booking row has {len(cells)} cells")
        
        if len(cells) < config.MIN_BOOKING_TABLE_CELLS:
            logger.debug(f"Skipping booking row {row_index + 1} - insufficient cells (need {config.MIN_BOOKING_TABLE_CELLS}, got {len(cells)})")
            continue

        try:
            booking_id = int(cells[0].text.strip())
            logger.debug(f"Extracted booking ID: {booking_id}")
            
            customer_name_tag = cells[1].find("strong")
            customer_name = customer_name_tag.text.strip() if customer_name_tag else ""
            logger.debug(f"Extracted customer name: '{customer_name}'")
            
            tickets = int(cells[2].text.strip())
            logger.debug(f"Extracted ticket count: {tickets}")
            
            address = cells[3].text.strip()
            logger.debug(f"Extracted address: '{address}'")
            
            email = cells[4].text.strip()
            logger.debug(f"Extracted email: '{email}'")
            
            phone = cells[5].text.strip()
            logger.debug(f"Extracted phone: '{phone}'")
            
            booking_date_str = cells[6].text.strip()
            logger.debug(f"Raw booking date string: '{booking_date_str}'")
            
            booking_date = datetime.strptime(booking_date_str, "%d/%m/%Y %H:%M:%S") if booking_date_str else None
            logger.debug(f"Parsed booking date: {booking_date}")

            booking = Booking(
                booking_id=booking_id,
                customer_name=customer_name,
                tickets=tickets,
                address=address,
                email=email,
                phone=phone,
                booking_date=booking_date,
                booking_status=status,
            )
            logger.debug(f"Created booking object: ID={booking_id}, customer='{customer_name}', tickets={tickets}, status='{status}'")
            yield booking
        except (ValueError, IndexError) as e:
            logger.warning(f"Error parsing booking row {row_index + 1}: {e}")
            logger.debug(f"Failed row had {len(cells)} cells with content: {[cell.text.strip() for cell in cells]}")
            continue

def _parse_paid_status(soup: BeautifulSoup) -> str:
    """
    Parse the paid status from the applicant details table.

    Args:
        soup: The BeautifulSoup object of the booking details page.

    Returns:
        The paid status string, or empty string if not found.
    """
    logger.debug("Starting to parse paid status from applicant details")
    
    h3s = soup.find_all("h3")
    logger.debug(f"Found {len(h3s)} h3 headers on booking details page")
    
    applicant_header = next((h3 for h3 in h3s if "Applicant details" in h3.get_text()), None)
    
    if applicant_header:
        logger.debug("Found 'Applicant details' header")
        table = applicant_header.find_next("table")
        if table and isinstance(table, Tag):
            logger.debug("Found applicant details table")
            tbody = table.find("tbody")
            if tbody and isinstance(tbody, Tag):
                logger.debug("Found tbody in applicant details table")
                row = tbody.find("tr")
                if row and isinstance(row, Tag):
                    cells = row.find_all("td")
                    logger.debug(f"Found {len(cells)} cells in applicant details row")
                    if len(cells) > config.PAID_STATUS_CELL_INDEX:
                        paid_status = cells[config.PAID_STATUS_CELL_INDEX].text.strip()
                        logger.debug(f"Extracted paid status: '{paid_status}'")
                        return paid_status
                    else:
                        logger.debug(f"Not enough cells for paid status (need index {config.PAID_STATUS_CELL_INDEX}, got {len(cells)} cells)")
                else:
                    logger.debug("No rows found in applicant details table")
            else:
                logger.debug("No tbody found in applicant details table")
        else:
            logger.debug("No table found after 'Applicant details' header")
    else:
        logger.debug("No 'Applicant details' header found")
    
    logger.debug("Returning empty paid status")
    return ""


def _parse_child_from_row(cells: list[Tag]) -> Child:
    """
    Parse a single child from a table row.

    Args:
        cells: List of table cells from the attendee details table.

    Returns:
        A Child object with parsed information.
    """
    logger.debug("Starting to parse child from attendee row")
    
    name = cells[0].text.strip()
    special_requirements = cells[2].text.strip()
    check_in_time = cells[3].text.strip()
    
    logger.debug(f"Extracted child name: '{name}'")
    logger.debug(f"Extracted special requirements: '{special_requirements}'")
    logger.debug(f"Extracted check-in time: '{check_in_time}'")
    
    child = Child(
        name=name,
        special_requirements=special_requirements,
        check_in_time=check_in_time,
    )

    # Parse date of birth
    dob_text = cells[1].text.strip()
    logger.debug(f"Raw date of birth text: '{dob_text}'")
    if dob_text:
        parsed_dob, _ = DateTimeParser.parse_date_string(dob_text)
        if parsed_dob:
            child.date_of_birth = parsed_dob
            logger.debug(f"Parsed date of birth: {parsed_dob}")
        else:
            logger.debug("Failed to parse date of birth")

    # Parse attendee data
    attendee_data_cell = cells[4]
    spans = attendee_data_cell.find_all("span")
    logger.debug(f"Found {len(spans)} spans in attendee data cell")
    
    # The questions and answers are separate span elements
    # The first span is the question, the second is the answer
    for i in range(0, len(spans), 2):
        question_span = spans[i]
        answer_span = spans[i + 1] if i + 1 < len(spans) else None

        if question_span and answer_span:
            question = question_span.text.strip().replace(":", "")
            answer = answer_span.text.strip()
            child.attendee_data[question] = answer
            logger.debug(f"Extracted attendee data - question: '{question}', answer: '{answer}'")
            
            # Extract specific fields
            if "medical needs" in question.lower():
                child.medical_conditions = answer
                logger.debug(f"Set medical conditions: '{answer}'")
    
    logger.debug(f"Finished parsing child: name='{child.name}', dob={child.date_of_birth}, attendee_data_count={len(child.attendee_data)}")
    return child


def _parse_children_from_attendee_table(soup: BeautifulSoup) -> list[Child]:
    """
    Parse all children from the attendee details table.

    Args:
        soup: The BeautifulSoup object of the booking details page.

    Returns:
        List of Child objects parsed from the table.
    """
    logger.debug("Starting to parse children from attendee details table")
    
    children = []
    h3s = soup.find_all("h3")
    logger.debug(f"Found {len(h3s)} h3 headers on booking details page")
    
    attendee_header = next((h3 for h3 in h3s if "Attendee details" in h3.get_text()), None)
    
    if attendee_header:
        logger.debug("Found 'Attendee details' header")
        table = attendee_header.find_next("table")
        if table and isinstance(table, Tag):
            logger.debug("Found attendee details table")
            tbody = table.find("tbody")
            if tbody and isinstance(tbody, Tag):
                logger.debug("Found tbody in attendee details table")
                rows = tbody.find_all("tr")
                logger.debug(f"Found {len(rows)} rows in attendee details table")
                
                for row_index, row in enumerate(rows):
                    logger.debug(f"Processing attendee row {row_index + 1}")
                    cells = row.find_all("td")
                    logger.debug(f"Attendee row has {len(cells)} cells")
                    
                    if len(cells) < config.MIN_ATTENDEE_TABLE_CELLS:
                        logger.debug(f"Skipping attendee row {row_index + 1} - insufficient cells (need {config.MIN_ATTENDEE_TABLE_CELLS}, got {len(cells)})")
                        continue
                    
                    child = _parse_child_from_row(cells)
                    children.append(child)
                    logger.debug(f"Added child to list: '{child.name}'")
            else:
                logger.debug("No tbody found in attendee details table")
        else:
            logger.debug("No table found after 'Attendee details' header")
    else:
        logger.debug("No 'Attendee details' header found")
    
    logger.debug(f"Finished parsing children. Total children found: {len(children)}")
    return children


def parse_booking_details(soup: BeautifulSoup, booking: Booking) -> None:
    """
    Parses the booking details from the individual booking view page.

    Args:
        soup: The BeautifulSoup object of the booking details page.
        booking: The booking to update with the details.
    """
    logger.debug(f"Starting to parse booking details for booking ID: {booking.booking_id}")
    
    # Parse paid status
    booking.paid_status = _parse_paid_status(soup)
    logger.debug(f"Set paid status: '{booking.paid_status}'")
    
    # Parse children data
    booking.children = _parse_children_from_attendee_table(soup)
    logger.debug(f"Set children count: {len(booking.children)}")
    
    logger.debug(f"Finished parsing booking details for booking ID: {booking.booking_id}. Final booking has {len(booking.children)} children and paid status: '{booking.paid_status}'")
