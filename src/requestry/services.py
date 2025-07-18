from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx
import tenacity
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
        before_sleep=tenacity.before_sleep_log(logger, "WARNING"),
    )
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

    @tenacity.retry(
        stop=tenacity.stop_after_attempt(3),
        wait=tenacity.wait_exponential(multiplier=1, min=4, max=10),
        retry=tenacity.retry_if_exception_type((httpx.HTTPStatusError, httpx.ConnectError, httpx.TimeoutException)),
        before_sleep=tenacity.before_sleep_log(logger, "WARNING"),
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

    def __init__(self, max_concurrent_requests: int = 5) -> None:
        """
        Initializes the AsyncScraperService.
        
        Args:
            max_concurrent_requests: Maximum number of concurrent requests to allow.
        """
        self.client = httpx.AsyncClient(base_url=BASE_URL, follow_redirects=True)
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
        before_sleep=tenacity.before_sleep_log(logger, "WARNING"),
    )
    async def login(self) -> None:
        """Logs into the Requestry system."""
        logger.info("Attempting to log in...")
        response = await self.client.get(LOGIN_URL)
        response.raise_for_status()
        self.csrf_token = self._get_csrf_token(response.text)

        login_data = {
            "Input.Email": REQUESTRY_USERNAME,
            "Input.Password": REQUESTRY_PASSWORD,
            "__RequestVerificationToken": self.csrf_token,
        }

        response = await self.client.post(LOGIN_URL, data=login_data)
        response.raise_for_status()

        if "Invalid login attempt." in response.text:
            raise ValueError("Invalid credentials.")

        logger.info("Login successful.")

    @tenacity.retry(
        stop=tenacity.stop_after_attempt(3),
        wait=tenacity.wait_exponential(multiplier=1, min=4, max=10),
        retry=tenacity.retry_if_exception_type((httpx.HTTPStatusError, httpx.ConnectError, httpx.TimeoutException)),
        before_sleep=tenacity.before_sleep_log(logger, "WARNING"),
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
