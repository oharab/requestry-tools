from __future__ import annotations

import argparse
import asyncio

from loguru import logger

from .cache import should_use_cache, get_cache_file_path, load_events_from_cache, save_events_to_cache
from .cloud_config import configure_for_cron, is_google_cloud_environment, validate_cloud_config
from .cloud_error_handler import CloudErrorHandler, setup_cloud_error_handling
from .config import validate_config
from .excel_exporter import export_to_excel
from .google_sheets_exporter import export_to_google_sheets, validate_google_sheets_config
from .scraper import run_scraper, run_scraper_async
from .services import AsyncScraperService, ScraperService
from .utils import configure_logger

async def main_async() -> None:
    """Main entry point for the Requestry scraper application."""
    # Configure for cron execution if in Google Cloud
    if is_google_cloud_environment():
        configure_for_cron()
        setup_cloud_error_handling()
    
    parser = argparse.ArgumentParser(description="Requestry Web Scraper")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run the scraper without saving the output file.",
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
    parser.add_argument(
        "--google-sheets",
        action="store_true",
        help="Export to Google Sheets instead of Excel (for Google Cloud deployment).",
    )
    parser.add_argument(
        "--sheets-title",
        type=str,
        default="Requestry_Data",
        help="Base title for Google Sheets document (default: Requestry_Data).",
    )
    parser.add_argument(
        "--disable-diff-tracking",
        action="store_true",
        help="Disable diff tracking and changes detection.",
    )
    parser.add_argument(
        "--disable-field-level-tracking",
        action="store_true",
        help="Disable field-level change tracking (only track record-level changes).",
    )
    parser.add_argument(
        "--clear-cache",
        action="store_true",
        help="Clear the parquet cache file before running.",
    )
    args = parser.parse_args()

    configure_logger(args.log_level)

    try:
        validate_config()
        validate_cloud_config()
        
        # Auto-enable Google Sheets in Google Cloud environment
        if is_google_cloud_environment() and not args.google_sheets:
            logger.info("Auto-enabling Google Sheets mode for Google Cloud environment")
            args.google_sheets = True
        
        # Validate Google Sheets configuration if using Google Sheets
        if args.google_sheets:
            validate_google_sheets_config()
        
        # Handle cache management
        if args.clear_cache and should_use_cache():
            from .cache import clear_cache
            clear_cache()
            logger.info("Cache cleared")
        
        # Check for cached data
        events = None
        cache_file = None
        
        if should_use_cache():
            cache_file = get_cache_file_path()
            logger.info(f"Parquet cache enabled. Cache file: {cache_file}")
            events = load_events_from_cache(cache_file)
            
            if events:
                logger.info(f"Loaded {len(events)} events from cache")
            else:
                logger.info("No cached data found or cache is invalid")
        
        # Run scraper if no cached data or caching disabled
        if events is None:
            # Determine diff tracking settings
            enable_diff_tracking = not args.disable_diff_tracking
            enable_field_level_tracking = not args.disable_field_level_tracking
            
            # Use async scraper for better performance
            if args.workers > 1:
                logger.info(f"Using async scraper with {args.workers} concurrent workers")
                events = await _run_async_scraper_with_cache(
                    args.workers, args.event_id, cache_file
                )
            else:
                logger.info("Using synchronous scraper (workers=1)")
                with ScraperService() as service:
                    events = run_scraper(service, event_id=args.event_id)
                    
                    # Save to cache if enabled
                    if should_use_cache() and cache_file and events:
                        save_events_to_cache(events, cache_file)
        
        # Determine diff tracking settings for export
        enable_diff_tracking = not args.disable_diff_tracking
        enable_field_level_tracking = not args.disable_field_level_tracking
        
        # Export the events
        _export_events(
            events, args.dry_run, args.google_sheets, args.sheets_title,
            enable_diff_tracking, enable_field_level_tracking
        )
    except Exception as e:
        logger.exception(f"An unexpected error occurred: {e}")
        CloudErrorHandler.handle_error_with_context(e, "main application")
        raise


async def _run_async_scraper_with_cache(workers: int, event_id: int | None, cache_file: str | None):
    """
    Run the async scraper and save to cache if enabled.
    
    Args:
        workers: Number of concurrent workers.
        event_id: Optional specific event ID to process.
        cache_file: Path to cache file if caching is enabled.
        
    Returns:
        List of scraped events.
    """
    async with AsyncScraperService(max_concurrent_requests=workers) as service:
        events = await run_scraper_async(service, event_id=event_id)
        
        # Save to cache if enabled
        if should_use_cache() and cache_file and events:
            save_events_to_cache(events, cache_file)
            
        return events


async def run_async_scraper(workers: int, event_id: int | None, dry_run: bool, use_google_sheets: bool, 
                           sheets_title: str, enable_diff_tracking: bool, enable_field_level_tracking: bool) -> None:
    """
    Run the async scraper with the specified number of workers.
    
    Args:
        workers: Number of concurrent workers.
        event_id: Optional specific event ID to process.
        dry_run: Whether to run in dry-run mode.
        use_google_sheets: Whether to export to Google Sheets.
        sheets_title: Base title for Google Sheets document.
        enable_diff_tracking: Whether to enable diff tracking.
        enable_field_level_tracking: Whether to enable field-level change tracking.
    """
    async with AsyncScraperService(max_concurrent_requests=workers) as service:
        events = await run_scraper_async(service, event_id=event_id)
        _export_events(events, dry_run, use_google_sheets, sheets_title, enable_diff_tracking, enable_field_level_tracking)


def _export_events(events, dry_run: bool, use_google_sheets: bool, sheets_title: str, 
                  enable_diff_tracking: bool, enable_field_level_tracking: bool) -> None:
    """
    Export events to either Excel or Google Sheets.
    
    Args:
        events: List of events to export.
        dry_run: Whether to run in dry-run mode.
        use_google_sheets: Whether to export to Google Sheets.
        sheets_title: Base title for Google Sheets document.
        enable_diff_tracking: Whether to enable diff tracking.
        enable_field_level_tracking: Whether to enable field-level change tracking.
    """
    if use_google_sheets:
        logger.info("Exporting to Google Sheets")
        spreadsheet_url = export_to_google_sheets(
            events, 
            dry_run, 
            sheets_title,
            enable_diff_tracking=enable_diff_tracking,
            enable_field_level_tracking=enable_field_level_tracking
        )
        if spreadsheet_url:
            logger.info(f"Google Sheets URL: {spreadsheet_url}")
    else:
        logger.info("Exporting to Excel")
        export_to_excel(events, dry_run, enable_diff_tracking)

def main() -> None:
    """Synchronous entry point that runs the async main function."""
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
