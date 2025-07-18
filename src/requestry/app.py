from __future__ import annotations

import argparse

from loguru import logger

from .excel_exporter import export_to_excel
from .scraper import run_scraper
from .services import ScraperService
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
    args = parser.parse_args()

    configure_logger(args.log_level)

    try:
        with ScraperService() as service:
            events = run_scraper(service)
            export_to_excel(events, args.dry_run)
    except Exception as e:
        logger.exception(f"An unexpected error occurred: {e}")

if __name__ == "__main__":
    main()
