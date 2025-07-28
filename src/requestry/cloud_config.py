from __future__ import annotations

import os
from typing import Final

import logging

# Get logger for this module
logger = logging.getLogger(__name__)


def validate_cloud_config() -> None:
    """Validate Google Cloud specific configuration for cloud-first application."""
    logger.info("Running in Cloud Run environment - using service account authentication")
    
    # In Cloud Run, credentials file should not be used
    if os.getenv("GOOGLE_SHEETS_CREDENTIALS_PATH"):
        logger.warning(
            "GOOGLE_SHEETS_CREDENTIALS_PATH is set but ignored in Cloud Run. "
            "Using Cloud Run service account authentication."
        )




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
    """Configure the application for cron job execution in Cloud Run."""
    logger.info("Configuring for cron job execution in Cloud Run")
    
    # Disable interactive features
    os.environ.setdefault("PYTHONUNBUFFERED", "1")  # Ensure logs are flushed
    
    # Set default log level for cron jobs
    if not os.getenv("LOG_LEVEL"):
        os.environ["LOG_LEVEL"] = "INFO"
    
    # Force Google Sheets mode (cloud-first application)
    logger.info("Auto-enabling Google Sheets mode for Cloud Run environment")
    os.environ["USE_GOOGLE_SHEETS"] = "true"


def get_recommended_cron_args() -> list[str]:
    """Get recommended command line arguments for cron jobs in Cloud Run."""
    args = []
    
    # Use multiple workers for better performance
    args.extend(["--workers", "3"])
    
    # Set appropriate log level
    args.extend(["--log-level", "INFO"])
    
    return args


# Google Cloud specific settings
CLOUD_PROJECT_ID: Final[str] = os.getenv("GOOGLE_CLOUD_PROJECT", "")

# Cron job settings
CRON_ENABLED: Final[bool] = os.getenv("CRON_ENABLED", "").lower() == "true"
CRON_SCHEDULE: Final[str] = os.getenv("CRON_SCHEDULE", "0 9 * * *")  # Daily at 9 AM