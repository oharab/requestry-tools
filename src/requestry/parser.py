from __future__ import annotations

from datetime import date, datetime, time
from typing import Any, Generator

from bs4 import BeautifulSoup, Tag
from loguru import logger

from .models import Booking, Child, Event

def parse_events(soup: BeautifulSoup) -> Generator[Event, Any, None]:
    """
    Parses the events page and yields Event objects.

    Args:
        soup: The BeautifulSoup object of the events page.

    Yields:
        Event objects.
    """
    table = soup.find("table", class_="ui celled table striped table-fixed clickable")
    if not table or not isinstance(table, Tag):
        return

    tbody = table.find("tbody")
    if not tbody or not isinstance(tbody, Tag):
        return

    for row in tbody.find_all("tr"):
        cells = row.find_all("td")
        if len(cells) < 3:
            continue

        name_tag = cells[0].find("strong")
        name = name_tag.text.strip() if name_tag else ""
        
        # Get the date cell content
        date_cell = cells[1]
        date_str = date_cell.get_text(separator="\n").strip()
        
        # Extract date and time from format "Monday, 28 July 2025\n09:30 to 13:30"
        date_part = ""
        start_time = ""
        end_time = ""
        
        # Split by newline to separate date and time
        if "\n" in date_str:
            parts = date_str.split("\n")
            date_part = parts[0].strip()
            time_part = parts[1].strip() if len(parts) > 1 else ""
        else:
            date_part = date_str
            time_part = ""
        
        # Parse the date part
        try:
            # Remove day name and parse "28 July 2025"
            date_words = date_part.split(",")[1].strip().split(" ")
            if len(date_words) >= 3:
                day = int(date_words[0])
                month_str = date_words[1]
                year = int(date_words[2])
                
                # Convert month name to number
                month_map = {
                    "January": 1, "February": 2, "March": 3, "April": 4,
                    "May": 5, "June": 6, "July": 7, "August": 8,
                    "September": 9, "October": 10, "November": 11, "December": 12
                }
                month = month_map.get(month_str, 1)
                
                date_obj = date(year, month, day)
                formatted_date = date_obj.strftime("%d/%m/%Y")
            else:
                formatted_date = date_part
        except (IndexError, ValueError):
            formatted_date = date_part
        
        # Parse the time part "09:30 to 13:30"
        if " to " in time_part:
            time_parts = time_part.split(" to ")
            if len(time_parts) == 2:
                start_time = time_parts[0].strip()
                end_time = time_parts[1].strip()

        bookings_link = cells[-1].find("a", href=lambda href: href and "EventBooking/Index" in href)
        if bookings_link and isinstance(bookings_link, Tag) and "href" in bookings_link.attrs:
            event_id = int(bookings_link["href"].split("/")[-1])
            yield Event(event_id=event_id, name=name, date=formatted_date, start_time=start_time, end_time=end_time)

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
    # Extract event name from header
    header = soup.find("h1", class_="ui header")
    if header:
        name_span = header.find("span")
        if name_span:
            name_text = name_span.get_text(strip=True)
            if "Bookings for " in name_text:
                event.name = name_text.replace("Bookings for ", "").strip()
    
    details_container = soup.find("div", class_="ui grid stackable")
    if not details_container or not isinstance(details_container, Tag):
        return

    # Location
    location_header = details_container.find("h2", class_="ui sub header", string="Location")
    if location_header and location_header.parent:
        location = location_header.next_sibling.strip()
        event.venue = location

    # Date and Time
    datetime_header = details_container.find("h2", class_="ui sub header", string="Date and time")
    if datetime_header and datetime_header.parent:
        datetime_span = datetime_header.parent.find("span", class_="ui-date")
        if datetime_span:
            datetime_text = datetime_span.get_text(separator="\n").strip()
            parts = [part.strip() for part in datetime_text.split("\n") if part.strip()]
            if len(parts) > 1:
                # Parse the date part
                date_part = parts[0].strip()
                try:
                    # Parse date like "Monday, 28 July 2025"
                    date_words = date_part.split(",")[1].strip().split(" ")
                    if len(date_words) >= 3:
                        day = int(date_words[0])
                        month_str = date_words[1]
                        year = int(date_words[2])
                        
                        month_map = {
                            "January": 1, "February": 2, "March": 3, "April": 4,
                            "May": 5, "June": 6, "July": 7, "August": 8,
                            "September": 9, "October": 10, "November": 11, "December": 12
                        }
                        month = month_map.get(month_str, 1)
                        
                        event.start_date = date(year, month, day)
                        event.end_date = date(year, month, day)  # Assuming same day for now
                except (ValueError, IndexError):
                    pass
                
                # Parse the time part
                time_part = parts[1].strip()
                if " to " in time_part:
                    time_parts = time_part.split(" to ")
                    if len(time_parts) == 2:
                        try:
                            start_time_str = time_parts[0].strip()
                            end_time_str = time_parts[1].strip()
                            
                            start_hour, start_minute = map(int, start_time_str.split(":"))
                            end_hour, end_minute = map(int, end_time_str.split(":"))
                            
                            event.start_time = time(start_hour, start_minute)
                            event.end_time = time(end_hour, end_minute)
                        except (ValueError, IndexError):
                            pass

def parse_bookings(soup: BeautifulSoup, status: str) -> Generator[Booking, Any, None]:
    """
    Parses the bookings from the event booking index page.

    Args:
        soup: The BeautifulSoup object of the event booking index page.
        status: The status of the bookings to parse.

    Yields:
        Booking objects.
    """
    tab_id_map = {
        "Confirmed": "Bookings",
        "Pending": "Pending-List",
        "Cancelled": "Cancelled-List",
        "Waiting List": "Wait-List",
    }
    tab_id = tab_id_map.get(status)
    if not tab_id:
        return

    tab_content = soup.find("div", class_="ui tab", attrs={"data-tab": tab_id})
    if not tab_content or not isinstance(tab_content, Tag):
        logger.warning(f"Could not find tab content for status: {status}")
        return
    
    table = tab_content.find("table", class_="ui celled table striped table-fixed clickable")
    if not table or not isinstance(table, Tag):
        return

    tbody = table.find("tbody")
    if not tbody or not isinstance(tbody, Tag):
        return

    for row in tbody.find_all("tr"):
        cells = row.find_all("td")
        if len(cells) < 8:
            continue

        try:
            booking_id = int(cells[0].text.strip())
            customer_name_tag = cells[1].find("strong")
            customer_name = customer_name_tag.text.strip() if customer_name_tag else ""
            tickets = int(cells[2].text.strip())
            address = cells[3].text.strip()
            email = cells[4].text.strip()
            phone = cells[5].text.strip()
            booking_date_str = cells[6].text.strip()
            booking_date = datetime.strptime(booking_date_str, "%d/%m/%Y %H:%M:%S") if booking_date_str else None

            yield Booking(
                booking_id=booking_id,
                customer_name=customer_name,
                tickets=tickets,
                address=address,
                email=email,
                phone=phone,
                booking_date=booking_date,
                booking_status=status,
            )
        except (ValueError, IndexError) as e:
            logger.warning(f"Error parsing booking row: {e}")
            continue

def parse_booking_details(soup: BeautifulSoup, booking: Booking) -> None:
    """
    Parses the booking details from the individual booking view page.

    Args:
        soup: The BeautifulSoup object of the booking details page.
        booking: The booking to update with the details.
    """
    # Paid Status from Applicant Details table
    h3s = soup.find_all("h3")
    applicant_header = next((h3 for h3 in h3s if "Applicant details" in h3.get_text()), None)
    booking.paid_status = ""  # Default to empty string
    if applicant_header:
        # Find the table that follows the h3
        table = applicant_header.find_next("table")
        if table and isinstance(table, Tag):
            tbody = table.find("tbody")
            if tbody and isinstance(tbody, Tag):
                row = tbody.find("tr")
                if row:
                    cells = row.find_all("td")
                    if len(cells) > 4:
                        booking.paid_status = cells[4].text.strip()

    # Child Data from Attendee Details table
    attendee_header = next((h3 for h3 in h3s if "Attendee details" in h3.get_text()), None)
    if attendee_header:
        # Find the table that follows the h3
        table = attendee_header.find_next("table")
        if table and isinstance(table, Tag):
            tbody = table.find("tbody")
            if tbody and isinstance(tbody, Tag):
                for row in tbody.find_all("tr"):
                    cells = row.find_all("td")
                    if len(cells) < 6:
                        continue

                    child = Child(
                        name=cells[0].text.strip(),
                        special_requirements=cells[2].text.strip(),
                        check_in_time=cells[3].text.strip(),
                    )

                    # Parse date of birth
                    dob_text = cells[1].text.strip()
                    if dob_text:
                        try:
                            # Parse "15 April 2017" format
                            dob_parts = dob_text.split(" ")
                            if len(dob_parts) >= 3:
                                day = int(dob_parts[0])
                                month_str = dob_parts[1]
                                year = int(dob_parts[2])
                                
                                month_map = {
                                    "January": 1, "February": 2, "March": 3, "April": 4,
                                    "May": 5, "June": 6, "July": 7, "August": 8,
                                    "September": 9, "October": 10, "November": 11, "December": 12
                                }
                                month = month_map.get(month_str, 1)
                                
                                child.date_of_birth = date(year, month, day)
                        except (ValueError, IndexError):
                            pass

                    # Parse attendee data
                    attendee_data_cell = cells[4]
                    spans = attendee_data_cell.find_all("span")
                    
                    # The questions and answers are separate span elements
                    # The first span is the question, the second is the answer
                    for i in range(0, len(spans), 2):
                        question_span = spans[i]
                        answer_span = spans[i + 1] if i + 1 < len(spans) else None

                        if question_span and answer_span:
                            question = question_span.text.strip().replace(":", "")
                            answer = answer_span.text.strip()
                            child.attendee_data[question] = answer
                            
                            # Extract specific fields
                            if "medical needs" in question.lower():
                                child.medical_conditions = answer
                    
                    booking.children.append(child)
