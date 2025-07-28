from __future__ import annotations

import sys
from typing import Any

import logging

# Get logger for this module
logger = logging.getLogger(__name__)


class CloudErrorHandler:
    """Error handler for Google Cloud specific issues."""

    @staticmethod
    def handle_google_sheets_error(error: Exception) -> None:
        """Handle Google Sheets specific errors."""
        error_message = str(error).lower()
        
        if "service account" in error_message:
            logger.error("Google Sheets Service Account Error:")
            logger.error("1. Ensure you have a valid service account JSON file")
            logger.error("2. Set GOOGLE_SHEETS_CREDENTIALS_PATH environment variable")
            logger.error("3. Or ensure default service account is properly configured")
            logger.error("4. Check that the service account has Google Sheets API access")
            
        elif "permission" in error_message or "access" in error_message:
            logger.error("Google Sheets Permission Error:")
            logger.error("1. Share the target Google Drive folder with the service account email")
            logger.error("2. Ensure the service account has 'Editor' permissions")
            logger.error("3. Check that Google Sheets API is enabled in your project")
            
        elif "quota" in error_message or "rate" in error_message:
            logger.error("Google Sheets API Quota Error:")
            logger.error("1. You may have exceeded the API rate limits")
            logger.error("2. Try reducing the number of concurrent workers")
            logger.error("3. Consider implementing exponential backoff in your requests")
            
        elif "not found" in error_message:
            logger.error("Google Sheets Not Found Error:")
            logger.error("1. Check that the target folder exists and is accessible")
            logger.error("2. Verify the GOOGLE_DRIVE_FOLDER_ID is correct")
            logger.error("3. Ensure the service account has access to the folder")
            
        else:
            logger.error(f"Google Sheets Error: {error}")
            logger.error("Check the Google Sheets API documentation for more details")

    @staticmethod
    def handle_authentication_error(error: Exception) -> None:
        """Handle authentication specific errors."""
        error_message = str(error).lower()
        
        if "credentials" in error_message:
            logger.error("Authentication Credentials Error:")
            logger.error("1. Check GOOGLE_APPLICATION_CREDENTIALS environment variable")
            logger.error("2. Verify the service account JSON file is valid")
            logger.error("3. Ensure the file path is correct and accessible")
            
        elif "token" in error_message:
            logger.error("Authentication Token Error:")
            logger.error("1. The service account token may be expired")
            logger.error("2. Try recreating the service account credentials")
            logger.error("3. Check that the service account is still active")
            
        else:
            logger.error(f"Authentication Error: {error}")

    @staticmethod
    def handle_network_error(error: Exception) -> None:
        """Handle network connectivity errors."""
        error_message = str(error).lower()
        
        if "timeout" in error_message:
            logger.error("Network Timeout Error:")
            logger.error("1. Check your internet connection")
            logger.error("2. Try increasing the request timeout")
            logger.error("3. Reduce the number of concurrent workers")
            
        elif "connection" in error_message:
            logger.error("Network Connection Error:")
            logger.error("1. Verify internet connectivity")
            logger.error("2. Check if Google APIs are accessible")
            logger.error("3. Try again after a few minutes")
            
        else:
            logger.error(f"Network Error: {error}")

    @staticmethod
    def handle_cloud_run_error(error: Exception) -> None:
        """Handle Cloud Run specific errors."""
        error_message = str(error).lower()
        
        if "memory" in error_message:
            logger.error("Cloud Run Memory Error:")
            logger.error("1. Increase memory allocation in Cloud Run configuration")
            logger.error("2. Reduce the number of concurrent workers")
            logger.error("3. Process events in smaller batches")
            
        elif "timeout" in error_message:
            logger.error("Cloud Run Timeout Error:")
            logger.error("1. Increase the timeout setting in Cloud Run")
            logger.error("2. Process fewer events per execution")
            logger.error("3. Consider using Cloud Functions for longer-running tasks")
            
        else:
            logger.error(f"Cloud Run Error: {error}")

    @staticmethod
    def handle_cloud_functions_error(error: Exception) -> None:
        """Handle Cloud Functions specific errors."""
        error_message = str(error).lower()
        
        if "timeout" in error_message:
            logger.error("Cloud Functions Timeout Error:")
            logger.error("1. Cloud Functions have a maximum execution time")
            logger.error("2. Consider processing events in smaller batches")
            logger.error("3. Use Cloud Run for longer-running tasks")
            
        elif "memory" in error_message:
            logger.error("Cloud Functions Memory Error:")
            logger.error("1. Increase memory allocation in function configuration")
            logger.error("2. Reduce the number of concurrent workers")
            logger.error("3. Process data in smaller chunks")
            
        else:
            logger.error(f"Cloud Functions Error: {error}")

    @staticmethod
    def handle_general_cloud_error(error: Exception) -> None:
        """Handle general Google Cloud errors."""
        error_message = str(error).lower()
        
        if "project" in error_message:
            logger.error("Google Cloud Project Error:")
            logger.error("1. Check GOOGLE_CLOUD_PROJECT environment variable")
            logger.error("2. Verify the project ID is correct")
            logger.error("3. Ensure the project has the required APIs enabled")
            
        elif "billing" in error_message:
            logger.error("Google Cloud Billing Error:")
            logger.error("1. Check that billing is enabled for your project")
            logger.error("2. Verify your billing account has sufficient credits")
            logger.error("3. Check for any billing alerts or issues")
            
        else:
            logger.error(f"Google Cloud Error: {error}")

    @classmethod
    def handle_error_with_context(cls, error: Exception, context: str = "") -> None:
        """
        Handle any error with additional context.
        
        Args:
            error: The exception that occurred.
            context: Additional context about where the error occurred.
        """
        logger.error(f"Error in {context}: {error}")
        
        # Determine error type and provide specific guidance
        error_type = type(error).__name__
        error_message = str(error).lower()
        
        if "google" in error_message and "sheets" in error_message:
            cls.handle_google_sheets_error(error)
        elif "authentication" in error_message or "credentials" in error_message:
            cls.handle_authentication_error(error)
        elif "network" in error_message or "connection" in error_message:
            cls.handle_network_error(error)
        elif "cloud run" in error_message:
            cls.handle_cloud_run_error(error)
        elif "cloud functions" in error_message:
            cls.handle_cloud_functions_error(error)
        elif "google cloud" in error_message:
            cls.handle_general_cloud_error(error)
        else:
            logger.error(f"Unhandled error type: {error_type}")
            logger.error("For more help, check the logs above and the project documentation")

    @staticmethod
    def log_environment_info() -> None:
        """Log environment information for debugging."""
        import os
        
        logger.info("Environment Information:")
        logger.info(f"Python version: {sys.version}")
        
        # Google Cloud environment variables
        cloud_vars = [
            "GOOGLE_CLOUD_PROJECT",
            "GOOGLE_APPLICATION_CREDENTIALS",
            "GOOGLE_SHEETS_CREDENTIALS_PATH",
            "GOOGLE_DRIVE_FOLDER_ID",
            "CLOUD_RUN_SERVICE",
            "K_SERVICE",
            "FUNCTION_NAME"
        ]
        
        for var in cloud_vars:
            value = os.getenv(var)
            if value:
                if "CREDENTIALS" in var:
                    logger.info(f"{var}: {'*' * 20} (hidden)")
                else:
                    logger.info(f"{var}: {value}")
            else:
                logger.info(f"{var}: Not set")


def setup_cloud_error_handling() -> None:
    """Set up comprehensive error handling for cloud environments."""
    def handle_exception(exc_type: type, exc_value: Any, exc_traceback: Any) -> None:
        """Global exception handler."""
        if issubclass(exc_type, KeyboardInterrupt):
            # Allow normal keyboard interrupt handling
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
        
        logger.error(f"Unhandled exception: {exc_type.__name__}: {exc_value}")
        CloudErrorHandler.handle_error_with_context(exc_value, "global exception handler")
        CloudErrorHandler.log_environment_info()
    
    # Set up global exception handler
    sys.excepthook = handle_exception
    logger.info("Cloud error handling configured")