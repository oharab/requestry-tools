from __future__ import annotations

import argparse
import asyncio
import logging

from .cloud_config import configure_for_cron
from .cloud_error_handler import CloudErrorHandler, setup_cloud_error_handling
from .google_sheets_exporter import export_to_google_sheets
from .scraper import run_scraper, run_scraper_async
from .services import AsyncScraperService, ScraperService
from .utils import configure_logger

# Get logger for this module
logger = logging.getLogger(__name__)

async def main_async() -> None:
    """Main entry point for the Requestry scraper application."""
    # Configure for cron execution in Cloud Run
    configure_for_cron()
    setup_cloud_error_handling()
    
    parser = argparse.ArgumentParser(description="Requestry Web Scraper")
    
    # Core scraping configuration
    parser.add_argument(
        "--url",
        type=str,
        required=True,
        help="Requestry admin URL (e.g., https://requestryadmin.barnsley.gov.uk/)",
    )
    parser.add_argument(
        "--username",
        type=str,
        required=True,
        help="Requestry login username",
    )
    parser.add_argument(
        "--password",
        type=str,
        required=True,
        help="Requestry login password",
    )
    
    # Google Cloud configuration
    parser.add_argument(
        "--credentials-file",
        type=str,
        required=True,
        help="Path to Google service account JSON credentials file",
    )
    parser.add_argument(
        "--drive-folder-id",
        type=str,
        help="Google Drive folder ID where sheets should be created",
    )
    parser.add_argument(
        "--user-impersonate",
        type=str,
        help="Email of Google Workspace user to impersonate for file ownership",
    )
    parser.add_argument(
        "--cloud-project",
        type=str,
        help="Google Cloud project ID",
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
        "--sheets-title",
        type=str,
        default="Requestry_Data",
        help="Base title for Google Sheets document (default: Requestry_Data).",
    )
    
    # Diff tracking options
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
    
    args = parser.parse_args()

    configure_logger(args.log_level)

    try:
        # Run scraper using async for better performance
        if args.workers > 1:
            logger.info(f"Using async scraper with {args.workers} concurrent workers")
            async with AsyncScraperService(
                base_url=args.url,
                username=args.username,
                password=args.password,
                max_concurrent_requests=args.workers
            ) as service:
                events = await run_scraper_async(service, event_id=args.event_id)
        else:
            logger.info("Using synchronous scraper (workers=1)")
            with ScraperService(
                base_url=args.url,
                username=args.username,
                password=args.password
            ) as service:
                events = run_scraper(service, event_id=args.event_id)
        
        # Export the events to Google Sheets
        _export_events(events, args)
    except Exception as e:
        logger.exception(f"An unexpected error occurred: {e}")
        CloudErrorHandler.handle_error_with_context(e, "main application")
        raise



def _export_events(events, args) -> None:
    """
    Export events to Google Sheets (cloud-first application).
    
    Args:
        events: List of events to export.
        args: Parsed command line arguments.
    """
    logger.info("Exporting to Google Sheets (cloud-first application)")
    
    # Extract configuration from args
    enable_diff_tracking = not args.disable_diff_tracking
    enable_field_level_tracking = not args.disable_field_level_tracking
    
    spreadsheet_url = export_to_google_sheets(
        events, 
        spreadsheet_title=args.sheets_title,
        credentials_path=args.credentials_file,
        folder_id=args.drive_folder_id,
        user_impersonate=args.user_impersonate,
        enable_diff_tracking=enable_diff_tracking,
        enable_field_level_tracking=enable_field_level_tracking
    )
    if spreadsheet_url:
        logger.info(f"Google Sheets URL: {spreadsheet_url}")

def main() -> None:
    """Synchronous entry point that runs the async main function."""
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
