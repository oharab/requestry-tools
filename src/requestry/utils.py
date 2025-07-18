from __future__ import annotations

import sys

from loguru import logger

from .config import LOG_FILE, LOG_LEVEL

def configure_logger(log_level: str = LOG_LEVEL) -> None:
    """
    Configures the logger for the application.

    Args:
        log_level (str, optional): The logging level to set. Defaults to LOG_LEVEL.
    """
    logger.remove()
    logger.add(sys.stderr, level=log_level)
    logger.add(LOG_FILE, level=log_level, rotation="10 MB")
