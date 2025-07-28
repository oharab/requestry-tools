from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

import httpx
import tenacity
from bs4 import BeautifulSoup, Tag

from .config import REQUEST_DELAY_SECONDS

# Get logger for this module
logger = logging.getLogger(__name__)

class ScraperService:
    """A service for handling HTTP requests to the Requestry system."""

    def __init__(self, base_url: str, username: str, password: str) -> None:
        """Initializes the ScraperService."""
        self.base_url = base_url
        self.username = username
        self.password = password
        self.client = httpx.Client(base_url=base_url, follow_redirects=True)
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
        
        Raises:
            ValueError: If CSRF token cannot be found in the page content.
        """
        soup = BeautifulSoup(content, "html.parser")
        token_element = soup.find("input", {"name": "__RequestVerificationToken"})
        if token_element and isinstance(token_element, Tag) and "value" in token_element.attrs:
            token_value = token_element["value"]
            if token_value and isinstance(token_value, str):
                return token_value
        
        logger.error("CSRF token not found in page content. This may indicate a login page change.")
        raise ValueError("CSRF token not found. The login page structure may have changed.")

    @tenacity.retry(
        stop=tenacity.stop_after_attempt(3),
        wait=tenacity.wait_exponential(multiplier=1, min=4, max=10),
        retry=tenacity.retry_if_exception_type((httpx.HTTPStatusError, httpx.ConnectError, httpx.TimeoutException)),
    )
    def login(self) -> None:
        """Logs into the Requestry system."""
        logger.info("Attempting to log in...")
        response = self.client.get("/Identity/Account/Login")
        response.raise_for_status()
        self.csrf_token = self._get_csrf_token(response.text)

        login_data = {
            "Input.Email": self.username,
            "Input.Password": self.password,
            "__RequestVerificationToken": self.csrf_token,
        }

        response = self.client.post("/Identity/Account/Login", data=login_data)
        response.raise_for_status()

        if "Invalid login attempt." in response.text:
            raise AuthenticationError("Invalid credentials provided")

        logger.info("Login successful.")

    @tenacity.retry(
        stop=tenacity.stop_after_attempt(3),
        wait=tenacity.wait_exponential(multiplier=1, min=4, max=10),
        retry=tenacity.retry_if_exception_type((httpx.HTTPStatusError, httpx.ConnectError, httpx.TimeoutException)),
    )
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


class AsyncScraperService:
    """An async service for handling HTTP requests to the Requestry system."""

    def __init__(self, base_url: str, username: str, password: str, max_concurrent_requests: int = 5) -> None:
        """
        Initializes the AsyncScraperService.
        
        Args:
            base_url: Base URL for the Requestry system.
            username: Login username.
            password: Login password.
            max_concurrent_requests: Maximum number of concurrent requests to allow.
        """
        self.base_url = base_url
        self.username = username
        self.password = password
        self.client = httpx.AsyncClient(base_url=base_url, follow_redirects=True)
        self.csrf_token: str | None = None
        self.semaphore = asyncio.Semaphore(max_concurrent_requests)
        self.max_concurrent_requests = max_concurrent_requests

    async def __aenter__(self) -> AsyncScraperService:
        """Enters the async context manager."""
        return self

    async def __aexit__(self, exc_type: Any, exc_value: Any, traceback: Any) -> None:
        """Exits the async context manager."""
        await self.client.aclose()

    def _get_csrf_token(self, content: str) -> str:
        """
        Extracts the CSRF token from the page content.

        Args:
            content: The HTML content of the page.

        Returns:
            The CSRF token.
        
        Raises:
            ValueError: If CSRF token cannot be found in the page content.
        """
        soup = BeautifulSoup(content, "html.parser")
        token_element = soup.find("input", {"name": "__RequestVerificationToken"})
        if token_element and isinstance(token_element, Tag) and "value" in token_element.attrs:
            token_value = token_element["value"]
            if token_value and isinstance(token_value, str):
                return token_value
        
        logger.error("CSRF token not found in page content. This may indicate a login page change.")
        raise ValueError("CSRF token not found. The login page structure may have changed.")

    @tenacity.retry(
        stop=tenacity.stop_after_attempt(3),
        wait=tenacity.wait_exponential(multiplier=1, min=4, max=10),
        retry=tenacity.retry_if_exception_type((httpx.HTTPStatusError, httpx.ConnectError, httpx.TimeoutException)),
    )
    async def login(self) -> None:
        """Logs into the Requestry system."""
        logger.info("Attempting to log in...")
        response = await self.client.get("/Identity/Account/Login")
        response.raise_for_status()
        self.csrf_token = self._get_csrf_token(response.text)

        login_data = {
            "Input.Email": self.username,
            "Input.Password": self.password,
            "__RequestVerificationToken": self.csrf_token,
        }

        response = await self.client.post("/Identity/Account/Login", data=login_data)
        response.raise_for_status()

        if "Invalid login attempt." in response.text:
            raise AuthenticationError("Invalid credentials provided")

        logger.info("Login successful.")

    @tenacity.retry(
        stop=tenacity.stop_after_attempt(3),
        wait=tenacity.wait_exponential(multiplier=1, min=4, max=10),
        retry=tenacity.retry_if_exception_type((httpx.HTTPStatusError, httpx.ConnectError, httpx.TimeoutException)),
    )
    async def get_page(self, url: str, params: dict[str, Any] | None = None) -> BeautifulSoup:
        """
        Fetches a page and returns its BeautifulSoup representation.
        Uses semaphore to limit concurrent requests.

        Args:
            url: The URL to fetch.
            params: The URL parameters.

        Returns:
            A BeautifulSoup object representing the page.
        """
        async with self.semaphore:
            await asyncio.sleep(REQUEST_DELAY_SECONDS)
            response = await self.client.get(url, params=params)
            response.raise_for_status()
            return BeautifulSoup(response.text, "lxml")
