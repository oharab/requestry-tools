"""Configuration constants for HTML parsing."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ParserConfig:
    """Configuration constants for HTML parsing operations."""
    
    # Table validation constants
    MIN_EVENT_TABLE_CELLS: int = 3
    MIN_BOOKING_TABLE_CELLS: int = 8
    MIN_ATTENDEE_TABLE_CELLS: int = 6
    PAID_STATUS_CELL_INDEX: int = 4
    
    # Excel/Sheets constraints
    EXCEL_SHEET_NAME_MAX_LENGTH: int = 31
    
    # CSS selectors
    EVENTS_TABLE_SELECTOR: str = "table.ui.celled.table.striped.table-fixed.clickable"
    BOOKING_TAB_SELECTOR: str = 'div.ui.tab[data-tab="{}"]'
    ATTENDEE_DETAILS_HEADER: str = "h3"
    
    # Booking status tabs
    CONFIRMED_TAB: str = "Bookings"
    PENDING_TAB: str = "Pending-List"
    CANCELLED_TAB: str = "Cancelled-List"
    WAITING_LIST_TAB: str = "Wait-List"
    
    @property
    def booking_tabs(self) -> list[str]:
        """Get all booking tab names."""
        return [
            self.CONFIRMED_TAB,
            self.PENDING_TAB,
            self.CANCELLED_TAB,
            self.WAITING_LIST_TAB
        ]
    
    def get_tab_selector(self, tab_name: str) -> str:
        """Get CSS selector for a specific booking tab."""
        return self.BOOKING_TAB_SELECTOR.format(tab_name)


# Default parser configuration instance
DEFAULT_PARSER_CONFIG = ParserConfig()