"""Tests for authentication utilities."""

import pytest
from bs4 import BeautifulSoup

from requestry.auth import CSRFTokenExtractor, CSRFProtectedClient
from requestry.exceptions import CSRFTokenError


class TestCSRFTokenExtractor:
    """Tests for CSRFTokenExtractor."""
    
    def test_extract_token_success(self):
        """Test successful CSRF token extraction."""
        html_content = '''
        <html>
            <body>
                <form>
                    <input name="__RequestVerificationToken" value="abc123def456" type="hidden" />
                </form>
            </body>
        </html>
        '''
        
        token = CSRFTokenExtractor.extract_token(html_content)
        assert token == "abc123def456"
    
    def test_extract_token_missing_input(self):
        """Test CSRF token extraction when input is missing."""
        html_content = '''
        <html>
            <body>
                <form>
                    <input name="other_field" value="some_value" type="hidden" />
                </form>
            </body>
        </html>
        '''
        
        with pytest.raises(CSRFTokenError, match="CSRF token not found"):
            CSRFTokenExtractor.extract_token(html_content)
    
    def test_extract_token_missing_value(self):
        """Test CSRF token extraction when value is missing."""
        html_content = '''
        <html>
            <body>
                <form>
                    <input name="__RequestVerificationToken" type="hidden" />
                </form>
            </body>
        </html>
        '''
        
        with pytest.raises(CSRFTokenError, match="CSRF token element has no value"):
            CSRFTokenExtractor.extract_token(html_content)
    
    def test_extract_token_empty_value(self):
        """Test CSRF token extraction when value is empty."""
        html_content = '''
        <html>
            <body>
                <form>
                    <input name="__RequestVerificationToken" value="" type="hidden" />
                </form>
            </body>
        </html>
        '''
        
        with pytest.raises(CSRFTokenError, match="CSRF token element has no value"):
            CSRFTokenExtractor.extract_token(html_content)
    
    def test_extract_token_malformed_html(self):
        """Test CSRF token extraction with malformed HTML."""
        html_content = '''
        <html>
            <body>
                <form>
                    <input name="__RequestVerificationToken"
        '''
        
        # Should not raise an exception during parsing, but should not find token
        with pytest.raises(CSRFTokenError, match="CSRF token not found"):
            CSRFTokenExtractor.extract_token(html_content)


class MockHTTPClient:
    """Mock HTTP client for testing CSRFProtectedClient."""
    
    def __init__(self, responses: dict[str, str]):
        self.responses = responses
        self.requests = []
    
    def get(self, url: str) -> str:
        self.requests.append(url)
        return self.responses.get(url, "")


class TestCSRFProtectedClient:
    """Tests for CSRFProtectedClient."""
    
    def test_get_csrf_token_success(self):
        """Test successful CSRF token retrieval."""
        html_content = '''
        <html>
            <body>
                <form>
                    <input name="__RequestVerificationToken" value="test_token_123" type="hidden" />
                </form>
            </body>
        </html>
        '''
        
        mock_client = MockHTTPClient({"/login": html_content})
        csrf_client = CSRFProtectedClient(mock_client)
        
        token = csrf_client.get_csrf_token("/login")
        assert token == "test_token_123"
        assert len(mock_client.requests) == 1
        assert mock_client.requests[0] == "/login"
    
    def test_get_csrf_token_cached(self):
        """Test that CSRF token is cached after first request."""
        html_content = '''
        <html>
            <body>
                <form>
                    <input name="__RequestVerificationToken" value="cached_token" type="hidden" />
                </form>
            </body>
        </html>
        '''
        
        mock_client = MockHTTPClient({"/login": html_content})
        csrf_client = CSRFProtectedClient(mock_client)
        
        # First call should make HTTP request
        token1 = csrf_client.get_csrf_token("/login")
        assert token1 == "cached_token"
        assert len(mock_client.requests) == 1
        
        # Second call should use cached token
        token2 = csrf_client.get_csrf_token("/login")
        assert token2 == "cached_token"
        assert len(mock_client.requests) == 1  # No additional request
    
    def test_invalidate_token(self):
        """Test token invalidation."""
        html_content = '''
        <html>
            <body>
                <form>
                    <input name="__RequestVerificationToken" value="fresh_token" type="hidden" />
                </form>
            </body>
        </html>
        '''
        
        mock_client = MockHTTPClient({"/login": html_content})
        csrf_client = CSRFProtectedClient(mock_client)
        
        # Get initial token
        token1 = csrf_client.get_csrf_token("/login")
        assert token1 == "fresh_token"
        assert len(mock_client.requests) == 1
        
        # Invalidate token
        csrf_client.invalidate_token()
        
        # Next call should make new HTTP request
        token2 = csrf_client.get_csrf_token("/login")
        assert token2 == "fresh_token"
        assert len(mock_client.requests) == 2  # New request made
    
    def test_get_csrf_token_extraction_error(self):
        """Test CSRF token retrieval when extraction fails."""
        html_content = '''
        <html>
            <body>
                <form>
                    <input name="other_field" value="not_csrf" type="hidden" />
                </form>
            </body>
        </html>
        '''
        
        mock_client = MockHTTPClient({"/login": html_content})
        csrf_client = CSRFProtectedClient(mock_client)
        
        with pytest.raises(CSRFTokenError):
            csrf_client.get_csrf_token("/login")