from __future__ import annotations

import os
from typing import Final

from loguru import logger


def validate_cloud_config() -> None:
    """Validate Google Cloud specific configuration."""
    # Check if running in Google Cloud environment
    if is_google_cloud_environment():
        logger.info("Running in Google Cloud environment")
        
        # Validate Google Cloud specific settings
        if not os.getenv("GOOGLE_APPLICATION_CREDENTIALS") and not os.getenv("GOOGLE_SHEETS_CREDENTIALS_PATH"):
            logger.warning(
                "Neither GOOGLE_APPLICATION_CREDENTIALS nor GOOGLE_SHEETS_CREDENTIALS_PATH is set. "
                "Using default service account authentication."
            )
    else:
        logger.info("Running in local environment")


def is_google_cloud_environment() -> bool:
    """Check if the application is running in Google Cloud."""
    # Common Google Cloud environment indicators
    gcloud_indicators = [
        "GOOGLE_CLOUD_PROJECT",
        "GCLOUD_PROJECT", 
        "GAE_APPLICATION",
        "CLOUD_RUN_SERVICE",
        "K_SERVICE",  # Cloud Run
        "FUNCTION_NAME",  # Cloud Functions
        "GOOGLE_APPLICATION_CREDENTIALS"
    ]
    
    return any(os.getenv(indicator) for indicator in gcloud_indicators)


def get_cloud_metadata() -> dict[str, str | None]:
    """Get Google Cloud metadata if available."""
    metadata = {}
    
    # Common Google Cloud environment variables
    cloud_vars = [
        "GOOGLE_CLOUD_PROJECT",
        "GCLOUD_PROJECT",
        "GAE_APPLICATION", 
        "CLOUD_RUN_SERVICE",
        "K_SERVICE",
        "FUNCTION_NAME",
        "GOOGLE_APPLICATION_CREDENTIALS"
    ]
    
    for var in cloud_vars:
        metadata[var] = os.getenv(var)
    
    return metadata


def configure_for_cron() -> None:
    """Configure the application for cron job execution."""
    logger.info("Configuring for cron job execution")
    
    # Disable interactive features
    os.environ.setdefault("PYTHONUNBUFFERED", "1")  # Ensure logs are flushed
    
    # Set default log level for cron jobs
    if not os.getenv("LOG_LEVEL"):
        os.environ["LOG_LEVEL"] = "INFO"
    
    # Force Google Sheets mode in Google Cloud environment
    if is_google_cloud_environment():
        logger.info("Auto-enabling Google Sheets mode for Google Cloud environment")
        os.environ["USE_GOOGLE_SHEETS"] = "true"


def get_recommended_cron_args() -> list[str]:
    """Get recommended command line arguments for cron jobs."""
    args = []
    
    # Always use Google Sheets in cloud environment
    if is_google_cloud_environment():
        args.append("--google-sheets")
    
    # Use multiple workers for better performance
    args.extend(["--workers", "3"])
    
    # Set appropriate log level
    args.extend(["--log-level", "INFO"])
    
    return args


# Google Cloud specific settings
CLOUD_PROJECT_ID: Final[str] = os.getenv("GOOGLE_CLOUD_PROJECT", "")
CLOUD_RUN_SERVICE: Final[str] = os.getenv("CLOUD_RUN_SERVICE", "")
CLOUD_FUNCTION_NAME: Final[str] = os.getenv("FUNCTION_NAME", "")

# Cron job settings
CRON_ENABLED: Final[bool] = os.getenv("CRON_ENABLED", "").lower() == "true"
CRON_SCHEDULE: Final[str] = os.getenv("CRON_SCHEDULE", "0 9 * * *")  # Daily at 9 AM