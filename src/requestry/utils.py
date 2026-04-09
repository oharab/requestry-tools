from __future__ import annotations

import logging
import sys
from typing import Any

# Import emulator support
from .emulators import is_emulator_mode, configure_emulator_logging




def configure_logger(log_level: str = "INFO") -> None:
    """
    Configures the logger for the Cloud Run native application or emulator mode.
    
    Uses Google Cloud Logging for Cloud Run or local file logging for emulator mode.

    Args:
        log_level (str, optional): The logging level to set. Defaults to INFO.
    """
    # Convert string log level to logging constant
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)

    # Check if running in emulator mode
    if is_emulator_mode():
        configure_emulator_logging()
        logging.info("Configured emulator logging for offline development")
        return

    # Cloud Run native: Use Google Cloud Logging
    try:
        import google.cloud.logging

        # Get the root logger and clear any existing handlers to prevent duplicates
        root_logger = logging.getLogger()
        root_logger.handlers.clear()
        root_logger.setLevel(numeric_level)

        # Create a Cloud Logging client
        client = google.cloud.logging.Client()

        # Attach a Google Cloud Logging handler to the root logger
        client.setup_logging(log_level=numeric_level)

        logging.info("Configured Google Cloud Logging for Cloud Run")

    except Exception as e:
        # Fallback to standard logging if Cloud Logging setup fails
        logging.basicConfig(
            level=numeric_level,
            format='%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
            stream=sys.stderr
        )
        logging.warning(f"Failed to setup Google Cloud Logging, using standard logging: {e}")



def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance for the specified name.
    
    Args:
        name: The name for the logger (typically __name__)
        
    Returns:
        A configured logger instance
    """
    return logging.getLogger(name)


# For backward compatibility, create module-level logger functions
def _get_module_logger() -> logging.Logger:
    """Get the module logger for this utils module."""
    return logging.getLogger(__name__)


# Provide module-level logging functions for convenience
def debug(message: str, *args: Any, **kwargs: Any) -> None:
    """Log a debug message."""
    _get_module_logger().debug(message, *args, **kwargs)


def info(message: str, *args: Any, **kwargs: Any) -> None:
    """Log an info message."""
    _get_module_logger().info(message, *args, **kwargs)


def warning(message: str, *args: Any, **kwargs: Any) -> None:
    """Log a warning message."""
    _get_module_logger().warning(message, *args, **kwargs)


def error(message: str, *args: Any, **kwargs: Any) -> None:
    """Log an error message."""
    _get_module_logger().error(message, *args, **kwargs)


def critical(message: str, *args: Any, **kwargs: Any) -> None:
    """Log a critical message."""
    _get_module_logger().critical(message, *args, **kwargs)
