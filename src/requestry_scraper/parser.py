"""Parses HTML content from Requestry pages."""

from typing import List, Dict, Optional
from bs4 import BeautifulSoup, Tag
from loguru import logger
from .models import ChildRecord


class BookingParser:
    """Parses HTML content to extract booking data."""

    @staticmethod
    def parse_booking_page(html_content: str, event_id: str, event_date: Optional[str]) -> List[ChildRecord]:
        """
        Parses the HTML of a single booking's detail page to create child records.

        Args:
            html_content: The HTML content of the booking detail page.
            event_id: The ID of the event this booking belongs to.
            event_date: The date of the event.

        Returns:
            A list of ChildRecord objects, one for each attendee in the booking.
        """
        soup = BeautifulSoup(html_content, "lxml")
        records = []
        
        base_record = ChildRecord(event_id=event_id, event_date=event_date)
        
        # Parse booking metadata
        BookingParser._parse_booking_metadata(soup, base_record)
        
        # Parse applicant details
        BookingParser._parse_applicant_details(soup, base_record)
        
        # Parse attendee details and create a record for each
        attendees = BookingParser._parse_attendees(soup)
        for attendee_data in attendees:
            record = base_record
            record.child_name = attendee_data.get("Name")
            record.child_dob = attendee_data.get("Date of birth")
            record.special_requirements = attendee_data.get("Special requirement")
            record.check_in_time = attendee_data.get("Check in time")
            
            span_data = BookingParser._extract_span_pairs(attendee_data["attendee_data_html"])
            record.free_school_meals = span_data.get("Does this child receive means-tested free school meals?")
            record.free_school_meals_code = span_data.get("Free school meals code")
            record.benefit_description = span_data.get("Please tell us why this child would benefit from attending the club")
            record.school_type = span_data.get("Type of school this child attends")
            record.emergency_contact = span_data.get("Emergency contact details (name and phone number)")
            record.medical_needs = span_data.get("Details of any medical needs / medication")
            record.doctor_details = span_data.get("Doctor details (name and phone number)")
            record.dietary_requirements = span_data.get("Special dietary requirement details")
            record.authorized_collection = span_data.get("Names of people authorised to collect this child from the club")
            record.special_educational_needs = span_data.get("Details of any special educational needs and if this child has an EHCP")
            record.allergy_details = span_data.get("Allergy details")
            record.declaration_status = span_data.get("Declaration")
            
            records.append(record)
            
        return records

    @staticmethod
    def _parse_booking_metadata(soup: BeautifulSoup, record: ChildRecord) -> None:
        """Parses booking metadata from the page."""
        try:
            booking_id_tag = soup.find('div', string='Booking Id')
            if booking_id_tag:
                record.booking_id = booking_id_tag.find_next_sibling('div').text.strip()

            status_tag = soup.find(lambda tag: 'Booking status' in tag.text)
            if status_tag:
                record.booking_status = status_tag.find_next_sibling().find('strong').text.strip()

            date_tag = soup.find(lambda tag: 'Booking date' in tag.text)
            if date_tag:
                record.booking_datetime = date_tag.find_next_sibling().text.strip()
                
        except AttributeError as e:
            logger.warning(f"Could not parse all booking metadata: {e}")

    @staticmethod
    def _parse_applicant_details(soup: BeautifulSoup, record: ChildRecord) -> None:
        """Parses applicant details from the first table."""
        try:
            table = soup.select_one("table.ui.celled.table.striped")
            if table:
                row = table.select_one("tbody tr")
                if row:
                    cells = row.select("td")
                    record.customer_name = cells[0].text.strip()
                    record.address = cells[1].text.strip()
                    record.email = cells[2].text.strip()
                    record.phone = cells[3].text.strip()
                    record.paid_status = cells[4].text.strip()
        except (AttributeError, IndexError) as e:
            logger.warning(f"Could not parse applicant details: {e}")
        
    @staticmethod
    def _parse_attendees(soup: BeautifulSoup) -> List[Dict[str, str]]:
        """Parses basic attendee info from the second table."""
        attendees = []
        table = soup.select("table.ui.celled.table.striped")[1]
        if not table:
            return attendees
            
        for row in table.select("tbody tr"):
            cells = row.select("td")
            attendees.append({
                "Name": cells[0].text.strip(),
                "Date of birth": cells[1].text.strip(),
                "Special requirement": cells[2].text.strip(),
                "Check in time": cells[3].text.strip(),
                "attendee_data_html": cells[4], # Pass the HTML for later parsing
            })
        return attendees

    @staticmethod
    def _extract_span_pairs(html_content: Tag) -> Dict[str, str]:
        """Extracts question-answer pairs from the attendee data column."""
        data = {}
        if not html_content:
            return data
            
        spans = html_content.find_all("span")
        for i in range(0, len(spans), 2):
            question_tag = spans[i]
            answer_tag = spans[i + 1] if (i + 1) < len(spans) else None
            if question_tag and answer_tag:
                question = question_tag.text.strip().rstrip(":")
                answer = answer_tag.text.strip()
                data[question] = answer
        return data 