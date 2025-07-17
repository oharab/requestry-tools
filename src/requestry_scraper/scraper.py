"""Core scraping functionality for Requestry."""

import httpx
from loguru import logger
from typing import Optional, List
from bs4 import BeautifulSoup
import time


class RequestryScraper:
    """A scraper for the Requestry booking system."""

    def __init__(self, base_url: str, client: httpx.Client) -> None:
        """
        Initializes the RequestryScraper.

        Args:
            base_url: The base URL of the Requestry system.
            client: An httpx.Client instance for making requests.
        """
        self.base_url = base_url
        self.client = client
        self.csrf_token: Optional[str] = None

    def _get_csrf_token(self, url: str) -> Optional[str]:
        """
        Extracts the CSRF token from a given URL.

        Args:
            url: The URL of the page containing the CSRF token.

        Returns:
            The CSRF token value, or None if not found.
        """
        try:
            response = self.client.get(url)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "lxml")
            token_element = soup.select_one('input[name="__RequestVerificationToken"]')
            if token_element and 'value' in token_element.attrs:
                return token_element['value']
            logger.error("CSRF token not found on page.")
            return None
        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logger.error(f"Error fetching CSRF token from {url}: {e}")
            return None

    def login(self, username: Optional[str], password: Optional[str]) -> bool:
        """
        Logs into the Requestry system using a CSRF token.

        Args:
            username: The username for login.
            password: The password for login.

        Returns:
            True if login is successful, False otherwise.
        """
        if not username or not password:
            logger.error("Username or password not provided.")
            return False

        login_url = f"{self.base_url}/Identity/Account/Login"
        logger.info(f"Attempting to get CSRF token from: {login_url}")
        self.csrf_token = self._get_csrf_token(login_url)

        if not self.csrf_token:
            logger.error("Could not retrieve CSRF token. Aborting login.")
            return False

        logger.debug(f"Retrieved CSRF token.")

        payload = {
            "Input.Email": username,
            "Input.Password": password,
            "Input.RememberMe": "false",
            "__RequestVerificationToken": self.csrf_token,
        }

        try:
            logger.info(f"Posting login credentials to: {login_url}")
            response = self.client.post(login_url, data=payload, follow_redirects=True)
            response.raise_for_status()

            # A successful login is confirmed by the presence of a "Sign out" link
            # and not being on the login page.
            if "Sign out" in response.text and "/Identity/Account/Login" not in str(response.url):
                logger.info("Login successful.")
                return True
            else:
                logger.error("Login failed. Check credentials or CSRF token handling.")
                logger.debug(f"Final URL after login attempt: {response.url}")
                soup = BeautifulSoup(response.text, "lxml")
                validation_error = soup.select_one(".validation-summary-errors")
                if validation_error:
                    error_text = ' '.join(validation_error.text.strip().split())
                    logger.error(f"Server validation error: {error_text}")
                else:
                    logger.debug("No validation summary error found. Dumping page content for analysis.")
                    logger.debug(f"Page content:\n{response.text}")
                return False
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error during login: {e}")
            return False
        except httpx.RequestError as e:
            logger.error(f"Request error during login: {e}")
            return False

    def fetch_all_event_ids(self) -> List[str]:
        """
        Fetches all event IDs from the main events page.

        Returns:
            A list of event IDs.
        """
        events_url = f"{self.base_url}/Event"
        try:
            time.sleep(1)  # Rate limiting
            response = self.client.get(events_url)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "lxml")
            # Selector needs to be confirmed from the actual page
            event_links = soup.select("a[href^='/EventBooking/Index/']")
            return [link['href'].split('/')[-1] for link in event_links]
        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logger.error(f"Error fetching event list from {events_url}: {e}")
            return []

    def fetch_event_details(self, event_id: str) -> Optional[str]:
        """
        Fetches the event date from the event's booking index page.
        
        Args:
            event_id: The ID of the event.
            
        Returns:
            The event date as a string, or None if not found.
        """
        event_url = f"{self.base_url}/EventBooking/Index/{event_id}"
        try:
            time.sleep(1) # Rate limiting
            response = self.client.get(event_url)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "lxml")
            # This selector is a guess and needs to be verified
            date_element = soup.select_one("span.event-date") # Placeholder selector
            if date_element:
                return date_element.text.strip()
            logger.warning(f"Could not find event date for event {event_id}")
            return None
        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logger.error(f"Error fetching details for event {event_id}: {e}")
            return None

    def fetch_booking_ids_for_event(self, event_id: str) -> List[str]:
        """
        Fetches all booking IDs for a given event from all categories.

        Args:
            event_id: The ID of the event to fetch bookings for.

        Returns:
            A list of booking IDs.
        """
        event_booking_url = f"{self.base_url}/EventBooking/Index/{event_id}"
        booking_ids = []
        try:
            time.sleep(1)  # Rate limiting
            response = self.client.get(event_booking_url)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "lxml")
            # This selector is a guess and needs to be verified
            links = soup.select("a[href^='/EventBooking/View/']")
            for link in links:
                booking_id = link['href'].split('/')[-1]
                if booking_id not in booking_ids:
                    booking_ids.append(booking_id)
            return booking_ids
        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logger.error(f"Error fetching bookings for event {event_id}: {e}")
            return []

    def fetch_booking_details_html(self, booking_id: str) -> Optional[str]:
        """
        Fetches the HTML content of a single booking's detail page.

        Args:
            booking_id: The ID of the booking to fetch.

        Returns:
            The HTML content of the page, or None if an error occurs.
        """
        booking_url = f"{self.base_url}/EventBooking/View/{booking_id}"
        try:
            time.sleep(1)  # Rate limiting
            response = self.client.get(booking_url)
            response.raise_for_status()
            return response.text
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error fetching booking page {booking_url}: {e}")
            return None
        except httpx.RequestError as e:
            logger.error(f"Request error fetching booking page {booking_url}: {e}")
            return None 