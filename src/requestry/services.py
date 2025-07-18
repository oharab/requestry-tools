from __future__ import annotations

import time
from typing import Any

import httpx
from bs4 import BeautifulSoup, Tag
from loguru import logger

from .config import (
    BASE_URL,
    LOGIN_URL,
    REQUESTRY_PASSWORD,
    REQUESTRY_USERNAME,
    REQUEST_DELAY_SECONDS,
)

class ScraperService:
    """A service for handling HTTP requests to the Requestry system."""

    def __init__(self) -> None:
        """Initializes the ScraperService."""
        self.client = httpx.Client(base_url=BASE_URL, follow_redirects=True)
        self.csrf_token: str | None = None

    def __enter__(self) -> ScraperService:
        """Enters the context manager."""
        return self

    def __exit__(self, exc_type: Any, exc_value: Any, traceback: Any) -> None:
        """Exits the context manager."""
        self.client.close()

    def _get_csrf_token(self, content: str) -> str:
        """
        Extracts the CSRF token from the page content.

        Args:
            content: The HTML content of the page.

        Returns:
            The CSRF token.
        """
        soup = BeautifulSoup(content, "html.parser")
        token_element = soup.find("input", {"name": "__RequestVerificationToken"})
        if token_element and isinstance(token_element, Tag) and "value" in token_element.attrs:
            return token_element["value"]
        raise ValueError("CSRF token not found.")

    def login(self) -> None:
        """Logs into the Requestry system."""
        logger.info("Attempting to log in...")
        response = self.client.get(LOGIN_URL)
        response.raise_for_status()
        self.csrf_token = self._get_csrf_token(response.text)

        login_data = {
            "Input.Email": REQUESTRY_USERNAME,
            "Input.Password": REQUESTRY_PASSWORD,
            "__RequestVerificationToken": self.csrf_token,
        }

        response = self.client.post(LOGIN_URL, data=login_data)
        response.raise_for_status()

        if "Invalid login attempt." in response.text:
            raise ValueError("Invalid credentials.")

        logger.info("Login successful.")

    def get_page(self, url: str, params: dict[str, Any] | None = None) -> BeautifulSoup:
        """
        Fetches a page and returns its BeautifulSoup representation.

        Args:
            url: The URL to fetch.
            params: The URL parameters.

        Returns:
            A BeautifulSoup object representing the page.
        """
        time.sleep(REQUEST_DELAY_SECONDS)
        response = self.client.get(url, params=params)
        response.raise_for_status()
        return BeautifulSoup(response.text, "lxml")
