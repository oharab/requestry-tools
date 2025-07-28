"""
Cloud authentication utilities for Google Cloud Run environments.
Cloud-first application designed for Google Cloud Run deployment.
"""

from __future__ import annotations

import json
import os
from typing import TYPE_CHECKING
import logging

from google.auth import default
from google.auth.exceptions import DefaultCredentialsError
from google.oauth2 import service_account

# Get logger for this module
logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from google.auth.credentials import Credentials




def get_google_credentials(
    user_impersonate: str | None = None,
    scopes: list[str] | None = None,
    credentials_path: str | None = None
) -> tuple[Credentials, str]:
    """
    Get Google credentials for Cloud Run environment with user impersonation support.
    This is a cloud-first application that only works in Google Cloud Run.
    
    Args:
        user_impersonate: Email of user to impersonate (required for proper operation).
        scopes: OAuth scopes to request.
    
    Returns:
        Tuple of (credentials, service_account_email)
    
    Raises:
        RuntimeError: If not running in Cloud Run or impersonation fails.
        DefaultCredentialsError: If unable to obtain credentials.
    """
    logger.info("=== Starting Google Cloud authentication process ===")
    logger.info(f"User impersonation requested: {user_impersonate}")
    logger.info(f"Requested scopes: {scopes}")
    
    # Cloud-first application - always assumes Cloud Run environment
    logger.info("Running in Cloud Run environment - using service account authentication")
    
    if scopes is None:
        scopes = [
            'https://www.googleapis.com/auth/spreadsheets',
            'https://www.googleapis.com/auth/drive'
        ]
        logger.debug(f"Using default scopes: {scopes}")
    
    logger.info("Getting Cloud Run service account credentials with impersonation verification")
    
    try:
        credentials, service_account_email = _get_cloud_run_credentials_with_impersonation(user_impersonate, scopes, credentials_path)
        logger.info("=== Google Cloud authentication completed successfully ===")
        return credentials, service_account_email
    except Exception as e:
        logger.error("=== Google Cloud authentication FAILED ===")
        logger.error(f"Authentication error: {e}")
        raise


def _get_cloud_run_credentials_with_impersonation(
    user_impersonate: str | None = None,
    scopes: list[str] | None = None,
    credentials_path: str | None = None
) -> tuple[Credentials, str]:
    """
    Get credentials for Cloud Run environment with proper domain-wide delegation.
    
    For domain-wide delegation to work, we need the service account JSON key to create
    impersonation credentials. This is different from ADC which only works for GCP APIs.
    
    Args:
        user_impersonate: Email of user to impersonate (required for domain-wide delegation).
        scopes: OAuth scopes to request.
    
    Returns:
        Tuple of (credentials, service_account_email)
        
    Raises:
        RuntimeError: If impersonation is required but fails.
        DefaultCredentialsError: If unable to obtain credentials.
    """
    logger.info("Starting Cloud Run credentials setup with domain-wide delegation")
    logger.debug(f"Requested scopes: {scopes}")
    logger.debug(f"User to impersonate: {user_impersonate}")
    
    if user_impersonate:
        # For domain-wide delegation, we need the service account JSON key
        logger.info("Domain-wide delegation requested - looking for service account JSON key")
        credentials, service_account_email = _get_domain_wide_delegation_credentials(
            user_impersonate, scopes, credentials_path
        )
        return credentials, service_account_email
    else:
        # For basic GCP API access, we can use default credentials
        logger.info("No impersonation requested - using default Cloud Run credentials")
        try:
            credentials, project_id = default(scopes=scopes)
            logger.info(f"Successfully obtained default credentials. Project ID: {project_id}")
            
            # Cast to Credentials type for type safety
            from google.auth.credentials import Credentials
            typed_credentials = credentials if isinstance(credentials, Credentials) else credentials
            
            # Get the service account email
            service_account_email = _get_cloud_run_service_account_email(typed_credentials, project_id)
            logger.info(f"Using Cloud Run service account: {service_account_email}")
            
            logger.warning(
                "No user impersonation specified. Files will be created under the service account. "
                "For proper operation, consider setting GOOGLE_USER_IMPERSONATE environment variable."
            )
            
            return typed_credentials, service_account_email
            
        except DefaultCredentialsError as e:
            logger.error(f"Failed to get Cloud Run credentials: {e}")
            logger.error(f"DefaultCredentialsError details: {str(e)}")
            raise RuntimeError(f"Cloud Run authentication failed: {e}")


def _get_domain_wide_delegation_credentials(
    user_impersonate: str,
    scopes: list[str] | None = None,
    credentials_path: str | None = None
) -> tuple[Credentials, str]:
    """
    Get credentials for domain-wide delegation using service account JSON key.
    
    This is required for Google Workspace APIs (Sheets, Drive) when impersonating users.
    
    Args:
        user_impersonate: Email of workspace user to impersonate
        scopes: OAuth scopes to request
        
    Returns:
        Tuple of (credentials, service_account_email)
        
    Raises:
        RuntimeError: If service account key not found or impersonation fails
    """
    logger.info(f"Setting up domain-wide delegation for user: {user_impersonate}")
    
    # Primary method: Use provided credentials_path or fallback to environment variable
    # This supports both explicit path arguments and Cloud Run with mounted secrets
    credentials_file = credentials_path or os.getenv('GOOGLE_APPLICATION_CREDENTIALS')
    service_account_info = None
    
    if credentials_file and os.path.exists(credentials_file):
        logger.info(f"Loading service account key from file: {credentials_file}")
        try:
            with open(credentials_file, 'r') as f:
                service_account_info = json.load(f)
            logger.debug("Successfully loaded service account JSON from file")
        except (json.JSONDecodeError, IOError) as e:
            logger.error(f"Failed to load service account key from file: {e}")
            raise RuntimeError(f"Cannot load service account key from {credentials_file}: {e}")
    else:
        # Fallback: try to get from environment variable (legacy support)
        service_account_key_json = os.getenv('GOOGLE_APPLICATION_CREDENTIALS_JSON')
        if service_account_key_json:
            logger.info("Loading service account key from GOOGLE_APPLICATION_CREDENTIALS_JSON environment variable (legacy)")
            logger.warning("Consider using Google Secret Manager with mounted file for better security")
            try:
                service_account_info = json.loads(service_account_key_json)
                logger.debug("Successfully parsed service account JSON from environment variable")
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse GOOGLE_APPLICATION_CREDENTIALS_JSON: {e}")
                raise RuntimeError("Invalid JSON in GOOGLE_APPLICATION_CREDENTIALS_JSON environment variable")
        else:
            logger.error("No service account key found for domain-wide delegation")
            logger.error("Required: GOOGLE_APPLICATION_CREDENTIALS pointing to service account JSON file")
            logger.error("Recommended: Use Google Secret Manager to mount credentials.json file")
            logger.error("Legacy fallback: GOOGLE_APPLICATION_CREDENTIALS_JSON environment variable")
            raise RuntimeError(
                "Service account JSON key required for domain-wide delegation. "
                "Set GOOGLE_APPLICATION_CREDENTIALS pointing to the JSON key file. "
                "For Cloud Run, use Google Secret Manager to mount the file securely."
            )
    
    if not service_account_info:
        raise RuntimeError("No service account information available")
    
    # Extract service account email
    service_account_email = service_account_info.get('client_email')
    if not service_account_email:
        raise RuntimeError("Service account JSON does not contain 'client_email' field")
    
    logger.info(f"Service account email: {service_account_email}")
    
    try:
        # Create credentials with domain-wide delegation
        logger.info("Creating domain-wide delegation credentials")
        credentials = service_account.Credentials.from_service_account_info(
            service_account_info,
            scopes=scopes,
            subject=user_impersonate  # This is the key for domain-wide delegation!
        )
        
        logger.info(f"Successfully created domain-wide delegation credentials for: {user_impersonate}")
        logger.debug(f"Credentials type: {type(credentials).__name__}")
        
        # Test the credentials
        logger.info("Testing domain-wide delegation credentials")
        try:
            import google.auth.transport.requests
            request = google.auth.transport.requests.Request()
            credentials.refresh(request)
            logger.info("Domain-wide delegation credentials verified successfully")
        except Exception as test_error:
            logger.error(f"Failed to verify domain-wide delegation credentials: {test_error}")
            logger.error("This might indicate:")
            logger.error("1. Domain-wide delegation not configured in Google Workspace Admin Console")
            logger.error("2. Incorrect scopes specified")
            logger.error("3. Target user doesn't exist or doesn't have necessary permissions")
            logger.error(f"4. Service account {service_account_email} not authorized for delegation")
            raise RuntimeError(f"Domain-wide delegation verification failed: {test_error}")
        
        return credentials, service_account_email
        
    except Exception as e:
        logger.error(f"Failed to create domain-wide delegation credentials: {e}")
        logger.error(f"Error type: {type(e).__name__}")
        logger.error(f"Error details: {str(e)}")
        
        # Additional debugging information
        if hasattr(e, 'response'):
            response = getattr(e, 'response', None)
            if response is not None:
                logger.error(f"HTTP response status: {getattr(response, 'status_code', 'N/A')}")
                logger.error(f"HTTP response text: {getattr(response, 'text', 'N/A')}")
        
        raise RuntimeError(f"Domain-wide delegation setup failed: {e}")


def _get_cloud_run_service_account_email(credentials, project_id: str) -> str:
    """
    Get the service account email for Cloud Run environment.
    
    Args:
        credentials: The default credentials object
        project_id: The Google Cloud project ID
        
    Returns:
        Service account email
    """
    logger.debug("Starting service account email retrieval")
    logger.debug(f"Project ID: {project_id}")
    logger.debug(f"Credentials type: {type(credentials).__name__}")
    
    # Try to get it from the credentials object first
    logger.debug("Checking if credentials object has service_account_email attribute")
    if hasattr(credentials, 'service_account_email'):
        email = credentials.service_account_email
        logger.debug(f"Found service_account_email attribute: {email}")
        # Check if we got "default" instead of actual email (Cloud Run issue)
        if email and email != "default":
            logger.info(f"Retrieved service account email from credentials object: {email}")
            return email
        elif email == "default":
            logger.warning("Credentials object returned 'default' instead of actual email - this is a Cloud Run issue")
        else:
            logger.debug("service_account_email attribute is None or empty")
    else:
        logger.debug("Credentials object does not have service_account_email attribute")
    
    # For Cloud Run, try to get it from metadata server
    logger.info("Attempting to retrieve service account email from Cloud Run metadata server")
    try:
        import requests
        # Cloud Run metadata server endpoint
        metadata_url = "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/email"
        headers = {"Metadata-Flavor": "Google"}
        
        logger.debug(f"Making request to metadata server: {metadata_url}")
        logger.debug(f"Request headers: {headers}")
        
        response = requests.get(metadata_url, headers=headers, timeout=5)
        logger.debug(f"Metadata server response status: {response.status_code}")
        logger.debug(f"Metadata server response headers: {dict(response.headers)}")
        logger.debug(f"Metadata server response text: '{response.text}'")
        
        if response.status_code == 200:
            email = response.text.strip()
            logger.info(f"Raw email from metadata server: '{email}'")
            
            # Check if we got "default" instead of actual email
            if email == "default":
                logger.warning("Metadata server returned 'default' instead of actual email address")
                logger.info("Trying alternative metadata endpoint for detailed service account info")
                
                # Try service account list endpoint instead of general info
                list_url = "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/"
                logger.debug(f"Making request to service accounts list endpoint: {list_url}")
                
                list_response = requests.get(list_url, headers=headers, timeout=5)
                logger.debug(f"Service accounts list response status: {list_response.status_code}")
                logger.debug(f"Service accounts list response text: '{list_response.text}'")
                
                if list_response.status_code == 200:
                    # The response should be a list of service account emails
                    service_accounts = list_response.text.strip().split('\n')
                    logger.debug(f"Available service accounts: {service_accounts}")
                    
                    # Filter out "default" and get actual emails
                    actual_emails = [sa for sa in service_accounts if sa != "default" and "@" in sa]
                    if actual_emails:
                        email = actual_emails[0]  # Use the first actual email
                        logger.info(f"Retrieved service account email from accounts list: {email}")
                        return email
                    else:
                        logger.warning("No actual email addresses found in service accounts list")
                
                # Try identity endpoint - this sometimes works in Cloud Run
                logger.info("Trying identity endpoint for service account information")
                identity_url = "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/identity?audience=https://example.com&format=full"
                identity_response = requests.get(identity_url, headers=headers, timeout=5)
                logger.debug(f"Identity endpoint response status: {identity_response.status_code}")
                
                if identity_response.status_code == 200:
                    try:
                        # Parse JWT token to extract email
                        import base64
                        import json
                        token = identity_response.text.strip()
                        # JWT tokens have 3 parts separated by dots
                        parts = token.split('.')
                        if len(parts) >= 2:
                            # Decode the payload (second part)
                            payload_encoded = parts[1]
                            # Add padding if needed
                            payload_encoded += '=' * (4 - len(payload_encoded) % 4)
                            payload_decoded = base64.urlsafe_b64decode(payload_encoded)
                            payload_data = json.loads(payload_decoded)
                            logger.debug(f"JWT payload: {payload_data}")
                            
                            # Extract email from JWT
                            if 'email' in payload_data:
                                email = payload_data['email']
                                logger.info(f"Retrieved service account email from JWT identity: {email}")
                                return email
                            elif 'sub' in payload_data and '@' in payload_data['sub']:
                                email = payload_data['sub']
                                logger.info(f"Retrieved service account email from JWT subject: {email}")
                                return email
                    except Exception as jwt_error:
                        logger.debug(f"Failed to parse JWT identity token: {jwt_error}")
                
                # Try getting project number for more accurate service account construction
                logger.info("Trying to get project number for accurate service account construction")
                project_url = "http://metadata.google.internal/computeMetadata/v1/project/numeric-project-id"
                project_response = requests.get(project_url, headers=headers, timeout=5)
                logger.debug(f"Project number response status: {project_response.status_code}")
                
                if project_response.status_code == 200:
                    project_number = project_response.text.strip()
                    logger.debug(f"Project number: {project_number}")
                    # The default Compute Engine service account uses project number
                    compute_sa_email = f"{project_number}-compute@developer.gserviceaccount.com"
                    logger.info(f"Constructed service account email using project number: {compute_sa_email}")
                    return compute_sa_email
                
            else:
                logger.info(f"Retrieved service account email from metadata server: {email}")
                return email
        else:
            logger.warning(f"Metadata server returned status {response.status_code}")
            
    except Exception as e:
        logger.error(f"Could not get service account email from metadata server: {e}")
        logger.error(f"Exception type: {type(e).__name__}")
        logger.error(f"Exception details: {str(e)}")
    
    # Try to get the default Compute Engine service account format
    logger.info("Attempting to construct service account email from project information")
    
    # For Cloud Run, the default service account is typically the Compute Engine default service account
    # Based on the logs, project_id is "requestry-scraper", so the proper format should be:
    cloud_run_sa_patterns = [
        f"{project_id}-compute@developer.gserviceaccount.com",  # Most common Cloud Run default SA
        f"service-{project_id}@gcp-sa-cloudrun.iam.gserviceaccount.com",  # Cloud Run specific SA
        f"{project_id}@appspot.gserviceaccount.com",           # App Engine default SA (sometimes used)
    ]
    
    logger.debug(f"Potential Cloud Run service account emails: {cloud_run_sa_patterns}")
    
    # Use the most common default for Cloud Run (Compute Engine SA)
    default_email = cloud_run_sa_patterns[0]
    logger.warning(f"Using constructed Cloud Run service account email: {default_email}")
    logger.warning("This is based on standard Cloud Run patterns - the actual email could not be retrieved from metadata")
    logger.info(f"If impersonation fails, verify that {default_email} has domain-wide delegation configured")
    
    return default_email



def get_service_account_email(credentials: Credentials) -> str:
    """
    Extract service account email from credentials for Cloud Run environment.
    
    Args:
        credentials: Google credentials object.
    
    Returns:
        Service account email address.
    """
    logger.debug("Extracting service account email from credentials object")
    logger.debug(f"Credentials type: {type(credentials).__name__}")
    logger.debug(f"Credentials attributes: {[attr for attr in dir(credentials) if not attr.startswith('__')]}")
    
    # Try different attributes that might contain the email
    email_attributes = ['service_account_email', 'signer_email', '_service_account_email']
    logger.debug(f"Trying email attributes: {email_attributes}")
    
    for attr in email_attributes:
        if hasattr(credentials, attr):
            email = getattr(credentials, attr)
            logger.debug(f"Found attribute '{attr}' with value: {email}")
            if email:
                logger.info(f"Extracted service account email from '{attr}': {email}")
                return email
        else:
            logger.debug(f"Attribute '{attr}' not found")
    
    # Fallback for impersonated credentials - use safe attribute access
    logger.debug("Checking for impersonated credentials (_source_credentials)")
    if hasattr(credentials, '_source_credentials'):
        source_creds = getattr(credentials, '_source_credentials', None)
        if source_creds:
            logger.debug(f"Found source credentials: {type(source_creds).__name__}")
            logger.info("Recursively extracting email from source credentials")
            return get_service_account_email(source_creds)
        else:
            logger.debug("_source_credentials attribute is None")
    else:
        logger.debug("No _source_credentials attribute found")
    
    # For Cloud Run, try to get from the project metadata
    logger.debug("Attempting to construct service account email from project metadata")
    project_id = os.getenv('GOOGLE_CLOUD_PROJECT')
    logger.debug(f"GOOGLE_CLOUD_PROJECT environment variable: {project_id}")
    
    if project_id:
        fallback_email = f"{project_id}@appspot.gserviceaccount.com"
        logger.warning(f"Using constructed service account email: {fallback_email}")
        return fallback_email
    
    logger.error("Could not determine service account email from any source")
    return "unknown@serviceaccount.com"