"""CSRF token extraction utility."""

from __future__ import annotations

import logging
from typing import Protocol

from bs4 import BeautifulSoup, Tag

from ..exceptions import CSRFTokenError

logger = logging.getLogger(__name__)


class CSRFTokenExtractor:
    """Extracts CSRF tokens from HTML content."""
    
    @staticmethod
    def extract_token(content: str) -> str:
        """
        Extract CSRF token from HTML content.
        
        Args:
            content: The HTML content containing the CSRF token.
            
        Returns:
            The extracted CSRF token.
            
        Raises:
            CSRFTokenError: If the CSRF token cannot be found.
        """
        soup = BeautifulSoup(content, "html.parser")
        token_element = soup.find("input", {"name": "__RequestVerificationToken"})
        
        if not token_element or not isinstance(token_element, Tag):
            logger.error("CSRF token element not found in page content")
            raise CSRFTokenError("CSRF token not found in page content")
        
        token_value = token_element.get("value")
        if not token_value:
            logger.error("CSRF token element found but has no value")
            raise CSRFTokenError("CSRF token element has no value")
        
        logger.debug(f"Successfully extracted CSRF token: {token_value[:10]}...")
        return str(token_value)


class HTTPClient(Protocol):
    """Protocol for HTTP clients that can extract CSRF tokens."""
    
    def get(self, url: str) -> str:
        """Get content from URL."""
        ...


class CSRFProtectedClient:
    """HTTP client wrapper that automatically handles CSRF tokens."""
    
    def __init__(self, client: HTTPClient):
        self._client = client
        self._csrf_token: str | None = None
        self._token_extractor = CSRFTokenExtractor()
    
    def get_csrf_token(self, login_url: str) -> str:
        """
        Get and cache CSRF token from login page.
        
        Args:
            login_url: URL to extract CSRF token from.
            
        Returns:
            The CSRF token.
        """
        if self._csrf_token is None:
            content = self._client.get(login_url)
            self._csrf_token = self._token_extractor.extract_token(content)
        
        return self._csrf_token
    
    def invalidate_token(self) -> None:
        """Invalidate the cached CSRF token."""
        self._csrf_token = None