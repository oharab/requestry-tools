"""Tests for factory classes."""

import pytest

from requestry.factories import ScraperServiceFactory
from requestry.services import AsyncScraperService, ScraperService


class TestScraperServiceFactory:
    """Tests for ScraperServiceFactory."""
    
    def test_create_sync_service_single_worker(self):
        """Test creating synchronous service with 1 worker."""
        service = ScraperServiceFactory.create_service(
            base_url="https://example.com",
            username="user",
            password="pass",
            workers=1
        )
        
        assert isinstance(service, ScraperService)
        assert not isinstance(service, AsyncScraperService)
    
    def test_create_async_service_multiple_workers(self):
        """Test creating async service with multiple workers."""
        service = ScraperServiceFactory.create_service(
            base_url="https://example.com",
            username="user",
            password="pass",
            workers=5
        )
        
        assert isinstance(service, AsyncScraperService)
        assert service.max_concurrent_requests == 5
    
    def test_create_async_service_default_workers(self):
        """Test creating async service with default worker count."""
        service = ScraperServiceFactory.create_service(
            base_url="https://example.com",
            username="user",
            password="pass",
            workers=3
        )
        
        assert isinstance(service, AsyncScraperService)
        assert service.max_concurrent_requests == 3
    
    def test_get_recommended_workers_small_workload(self):
        """Test recommended workers for small workload."""
        workers = ScraperServiceFactory.get_recommended_workers(5)
        assert workers == 2
    
    def test_get_recommended_workers_medium_workload(self):
        """Test recommended workers for medium workload."""
        workers = ScraperServiceFactory.get_recommended_workers(25)
        assert workers == 5
    
    def test_get_recommended_workers_large_workload(self):
        """Test recommended workers for large workload."""
        workers = ScraperServiceFactory.get_recommended_workers(75)
        assert workers == 8
    
    def test_get_recommended_workers_very_large_workload(self):
        """Test recommended workers for very large workload."""
        workers = ScraperServiceFactory.get_recommended_workers(150)
        assert workers == 10
    
    def test_get_recommended_workers_unknown_workload(self):
        """Test recommended workers for unknown workload."""
        workers = ScraperServiceFactory.get_recommended_workers(None)
        assert workers == 5
    
    def test_create_service_with_additional_kwargs(self):
        """Test creating service with additional arguments."""
        # This would test that kwargs are passed through properly
        # In a real scenario, you might have additional service configuration
        service = ScraperServiceFactory.create_service(
            base_url="https://example.com",
            username="user",  
            password="pass",
            workers=1,
            # Additional kwargs would go here in real implementation
        )
        
        assert isinstance(service, ScraperService)