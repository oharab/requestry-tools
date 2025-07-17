"""Main entry point for the Requestry scraper."""

import os
import httpx
import argparse
import time
from dotenv import load_dotenv
from loguru import logger
from rich.progress import Progress
from .scraper import RequestryScraper
from .parser import BookingParser
from .excel_exporter import ExcelExporter
from .models import ChildRecord

logger.add("scraper.log", rotation="10 MB", level="DEBUG")

def main() -> None:
    """Main function to run the Requestry scraper."""
    start_time = time.time()
    parser = argparse.ArgumentParser(description="Scrape booking data from Requestry.")
    parser.add_argument("--dry-run", action="store_true", help="Run the scraper without exporting to Excel.")
    args = parser.parse_args()

    load_dotenv()
    base_url = "https://requestryadmin.barnsley.gov.uk"
    username = os.environ.get("REQUESTRY_USERNAME")
    password = os.environ.get("REQUESTRY_PASSWORD")

    all_records: list[ChildRecord] = []
    total_bookings_processed = 0

    with httpx.Client(timeout=30.0) as client, Progress() as progress:
        scraper = RequestryScraper(base_url=base_url, client=client)
        if not scraper.login(username, password):
            return

        event_ids = scraper.fetch_all_event_ids()
        event_task = progress.add_task("[cyan]Scraping events...", total=len(event_ids))

        for event_id in event_ids:
            event_date = scraper.fetch_event_details(event_id)
            booking_ids = scraper.fetch_booking_ids_for_event(event_id)
            total_bookings_processed += len(booking_ids)
            booking_task = progress.add_task(f"[magenta]Scraping bookings for Event {event_id}...", total=len(booking_ids))

            for booking_id in booking_ids:
                html_content = scraper.fetch_booking_details_html(booking_id)
                if html_content:
                    child_records = BookingParser.parse_booking_page(html_content, event_id, event_date)
                    all_records.extend(child_records)
                progress.update(booking_task, advance=1)
            
            progress.update(event_task, advance=1)

        if args.dry_run:
            logger.info("Dry run complete. No data was exported.")
        elif all_records:
            ExcelExporter.export_child_records(all_records, "requestry_bookings.xlsx")
            logger.info(f"Scraping complete. Exported {len(all_records)} records.")
        else:
            logger.warning("No records were scraped.")
    
    end_time = time.time()
    
    # Enhanced summary logging
    logger.info("--- Scraping Summary ---")
    logger.info(f"Total events processed: {len(event_ids)}")
    logger.info(f"Total bookings found: {total_bookings_processed}")
    logger.info(f"Total child records extracted: {len(all_records)}")
    logger.info(f"Total processing time: {end_time - start_time:.2f} seconds.")
    logger.info("------------------------")


if __name__ == "__main__":
    main()
