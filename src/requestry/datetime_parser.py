"""Date and time parsing utilities for Requestry."""

from __future__ import annotations

from datetime import date, time
from typing import Final

import logging

# Get logger for this module
logger = logging.getLogger(__name__)

# Month name to number mapping
MONTH_MAP: Final[dict[str, int]] = {
    "January": 1,
    "February": 2,
    "March": 3,
    "April": 4,
    "May": 5,
    "June": 6,
    "July": 7,
    "August": 8,
    "September": 9,
    "October": 10,
    "November": 11,
    "December": 12,
}


class DateTimeParser:
    """Utility class for parsing date and time strings from HTML content."""

    @classmethod
    def parse_date_string(cls, date_str: str) -> tuple[date | None, str]:
        """
        Parse a date string in the format "Monday, 28 July 2025" or similar.

        Args:
            date_str: The date string to parse.

        Returns:
            A tuple of (parsed_date, formatted_date_string).
            If parsing fails, returns (None, original_string).
        """
        logger.debug(f"DateTimeParser: Starting to parse date string: '{date_str}'")
        
        try:
            # Remove day name and parse "28 July 2025"
            if "," in date_str:
                date_words = date_str.split(",")[1].strip().split(" ")
                logger.debug(f"DateTimeParser: Split date after comma: {date_words}")
            else:
                date_words = date_str.strip().split(" ")
                logger.debug(f"DateTimeParser: Split date words: {date_words}")
            
            if len(date_words) >= 3:
                day = int(date_words[0])
                month_str = date_words[1]
                year = int(date_words[2])
                
                logger.debug(f"DateTimeParser: Extracted day={day}, month='{month_str}', year={year}")
                
                month = MONTH_MAP.get(month_str, 1)
                if month_str not in MONTH_MAP:
                    logger.debug(f"DateTimeParser: Month '{month_str}' not found in MONTH_MAP, using default month=1")
                else:
                    logger.debug(f"DateTimeParser: Mapped month '{month_str}' to {month}")
                
                date_obj = date(year, month, day)
                formatted_date = date_obj.strftime("%d/%m/%Y")
                
                logger.debug(f"DateTimeParser: Successfully parsed date: {date_obj} -> formatted: '{formatted_date}'")
                return date_obj, formatted_date
            else:
                logger.debug(f"DateTimeParser: Insufficient date words (need 3, got {len(date_words)})")
                return None, date_str
        except (IndexError, ValueError) as e:
            logger.warning(f"DateTimeParser: Failed to parse date string '{date_str}': {e}")
            return None, date_str

    @classmethod
    def parse_time_range(cls, time_str: str) -> tuple[time | None, time | None]:
        """
        Parse a time range string in the format "09:30 to 13:30".

        Args:
            time_str: The time range string to parse.

        Returns:
            A tuple of (start_time, end_time).
            If parsing fails, returns (None, None).
        """
        logger.debug(f"DateTimeParser: Starting to parse time range: '{time_str}'")
        
        try:
            if " to " in time_str:
                time_parts = time_str.split(" to ")
                logger.debug(f"DateTimeParser: Split time parts: {time_parts}")
                
                if len(time_parts) == 2:
                    start_time_str = time_parts[0].strip()
                    end_time_str = time_parts[1].strip()
                    
                    logger.debug(f"DateTimeParser: Parsing start time: '{start_time_str}'")
                    logger.debug(f"DateTimeParser: Parsing end time: '{end_time_str}'")
                    
                    start_hour, start_minute = map(int, start_time_str.split(":"))
                    end_hour, end_minute = map(int, end_time_str.split(":"))
                    
                    logger.debug(f"DateTimeParser: Start time components: {start_hour}:{start_minute}")
                    logger.debug(f"DateTimeParser: End time components: {end_hour}:{end_minute}")
                    
                    start_time = time(start_hour, start_minute)
                    end_time = time(end_hour, end_minute)
                    
                    logger.debug(f"DateTimeParser: Successfully parsed time range: {start_time} to {end_time}")
                    return start_time, end_time
                else:
                    logger.debug(f"DateTimeParser: Expected 2 time parts, got {len(time_parts)}")
            else:
                logger.debug("DateTimeParser: No ' to ' separator found in time string")
            
            logger.debug("DateTimeParser: Returning None for time range")
            return None, None
        except (ValueError, IndexError) as e:
            logger.warning(f"DateTimeParser: Failed to parse time range '{time_str}': {e}")
            return None, None

    @classmethod
    def parse_time_string(cls, time_str: str) -> str:
        """
        Parse a time string and return it in a consistent format.

        Args:
            time_str: The time string to parse.

        Returns:
            The formatted time string or the original string if parsing fails.
        """
        try:
            if ":" in time_str:
                parts = time_str.split(":")
                if len(parts) == 2:
                    hour = int(parts[0])
                    minute = int(parts[1])
                    return f"{hour:02d}:{minute:02d}"
            return time_str
        except (ValueError, IndexError) as e:
            logger.warning(f"Failed to parse time string '{time_str}': {e}")
            return time_str

    @classmethod
    def parse_datetime_content(cls, datetime_text: str) -> tuple[date | None, date | None, time | None, time | None]:
        """
        Parse combined date and time content from HTML.

        Args:
            datetime_text: The datetime text containing date and time information.

        Returns:
            A tuple of (start_date, end_date, start_time, end_time).
        """
        logger.debug(f"DateTimeParser: Starting to parse datetime content: '{datetime_text}'")
        
        parts = [part.strip() for part in datetime_text.split("\n") if part.strip()]
        logger.debug(f"DateTimeParser: Split datetime parts: {parts}")
        
        start_date = None
        end_date = None
        start_time = None
        end_time = None
        
        if len(parts) > 1:
            # Parse the date part
            date_part = parts[0].strip()
            logger.debug(f"DateTimeParser: Parsing date part: '{date_part}'")
            parsed_date, _ = cls.parse_date_string(date_part)
            if parsed_date:
                start_date = parsed_date
                end_date = parsed_date  # Assuming same day for now
                logger.debug(f"DateTimeParser: Set start_date and end_date to: {parsed_date}")
            
            # Parse the time part
            time_part = parts[1].strip()
            logger.debug(f"DateTimeParser: Parsing time part: '{time_part}'")
            parsed_start_time, parsed_end_time = cls.parse_time_range(time_part)
            if parsed_start_time and parsed_end_time:
                start_time = parsed_start_time
                end_time = parsed_end_time
                logger.debug(f"DateTimeParser: Set start_time to: {parsed_start_time}, end_time to: {parsed_end_time}")
        else:
            logger.debug(f"DateTimeParser: Not enough parts to parse datetime (need >1, got {len(parts)})")
        
        logger.debug(f"DateTimeParser: Final result - start_date: {start_date}, end_date: {end_date}, start_time: {start_time}, end_time: {end_time}")
        return start_date, end_date, start_time, end_time