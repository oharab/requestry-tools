from __future__ import annotations

import argparse
import asyncio

from loguru import logger

from .config import validate_config
from .excel_exporter import export_to_excel
from .scraper import run_scraper, run_scraper_async
from .services import AsyncScraperService, ScraperService
from .utils import configure_logger

def main() -> None:
    """Main entry point for the Requestry scraper application."""
    parser = argparse.ArgumentParser(description="Requestry Web Scraper")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run the scraper without saving the Excel file.",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        type=str,
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Set the logging level.",
    )
    parser.add_argument(
        "--event-id",
        type=int,
        help="Only process a specific event ID instead of all events.",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=5,
        help="Number of concurrent workers for async processing (default: 5).",
    )
    args = parser.parse_args()

    configure_logger(args.log_level)

    try:
        validate_config()
        
        # Use async scraper for better performance
        if args.workers > 1:
            logger.info(f"Using async scraper with {args.workers} concurrent workers")
            asyncio.run(run_async_scraper(args.workers, args.event_id, args.dry_run))
        else:
            logger.info("Using synchronous scraper (workers=1)")
            with ScraperService() as service:
                events = run_scraper(service, event_id=args.event_id)
                export_to_excel(events, args.dry_run)
    except Exception as e:
        logger.exception(f"An unexpected error occurred: {e}")


async def run_async_scraper(workers: int, event_id: int | None, dry_run: bool) -> None:
    """
    Run the async scraper with the specified number of workers.
    
    Args:
        workers: Number of concurrent workers.
        event_id: Optional specific event ID to process.
        dry_run: Whether to run in dry-run mode.
    """
    async with AsyncScraperService(max_concurrent_requests=workers) as service:
        events = await run_scraper_async(service, event_id=event_id)
        export_to_excel(events, dry_run)

if __name__ == "__main__":
    main()
