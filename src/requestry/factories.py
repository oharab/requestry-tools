"""Factory classes for creating Requestry services and components."""

from __future__ import annotations

import logging
from typing import Any, Union

from .services import AsyncScraperService, ScraperService

logger = logging.getLogger(__name__)


class ScraperServiceFactory:
    """Factory for creating appropriate ScraperService instances."""
    
    @staticmethod
    def create_service(
        base_url: str,
        username: str,
        password: str,
        workers: int = 1,
        **kwargs: Any
    ) -> Union[ScraperService, AsyncScraperService]:
        """
        Create appropriate scraper service based on worker count.
        
        Args:
            base_url: Base URL for the scraper service.
            username: Username for authentication.
            password: Password for authentication.
            workers: Number of concurrent workers.
            **kwargs: Additional arguments for service initialization.
            
        Returns:
            ScraperService for single worker, AsyncScraperService for multiple workers.
        """
        if workers > 1:
            logger.info(f"Creating AsyncScraperService with {workers} workers")
            return AsyncScraperService(
                base_url=base_url,
                username=username,
                password=password,
                max_concurrent_requests=workers,
                **kwargs
            )
        else:
            logger.info("Creating synchronous ScraperService")
            return ScraperService(
                base_url=base_url,
                username=username,
                password=password,
                **kwargs
            )
    
    @staticmethod
    def get_recommended_workers(event_count: int | None = None) -> int:
        """
        Get recommended number of workers based on event count.
        
        Args:
            event_count: Number of events to process (if known).
            
        Returns:
            Recommended number of workers.
        """
        if event_count is None:
            return 5  # Default for unknown workloads
        
        if event_count <= 10:
            return 2
        elif event_count <= 50:
            return 5
        elif event_count <= 100:
            return 8
        else:
            return 10  # Max recommended workers