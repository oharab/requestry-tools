#!/usr/bin/env python3
"""
Deployment script for Requestry Cloud Run native application.

This script loads environment variables from .env and deploys the application
to Google Cloud Run with proper configuration.
"""

import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List

try:
    from dotenv import load_dotenv
except ImportError:
    print("Error: python-dotenv not installed. Run: pip install python-dotenv")
    sys.exit(1)


def load_environment_variables() -> Dict[str, str]:
    """Load environment variables from .env file."""
    env_file = Path('.env')
    
    if not env_file.exists():
        print("Error: .env file not found in current directory")
        print("Create a .env file with your configuration variables")
        sys.exit(1)
    
    # Load environment variables
    load_dotenv(env_file)
    
    # Required environment variables for Cloud Run deployment
    required_vars = [
        'GOOGLE_CLOUD_PROJECT',
        'REQUESTRY_URL',
        'REQUESTRY_USERNAME', 
        'REQUESTRY_PASSWORD',
        'GOOGLE_DRIVE_FOLDER_ID',
        'GOOGLE_USER_IMPERSONATE'
    ]
    
    # Optional environment variables
    optional_vars = [
        'GOOGLE_SHEETS_TITLE',
        'CLOUD_RUN_SERVICE_NAME',
        'CLOUD_RUN_REGION',
        'CLOUD_RUN_MEMORY',
        'CLOUD_RUN_CPU',
        'CLOUD_RUN_TIMEOUT',
        'CLOUD_RUN_CONCURRENCY',
        'SERVICE_ACCOUNT_KEY_SECRET',
        'SERVICE_ACCOUNT_EMAIL',
        'DEPLOYMENT_NON_INTERACTIVE'
    ]
    
    env_vars = {}
    missing_vars = []
    
    # Check required variables
    for var in required_vars:
        value = os.getenv(var)
        if not value:
            missing_vars.append(var)
        else:
            env_vars[var] = value
    
    if missing_vars:
        print("Error: Missing required environment variables:")
        for var in missing_vars:
            print(f"  - {var}")
        sys.exit(1)
    
    # Add optional variables if present
    for var in optional_vars:
        value = os.getenv(var)
        if value:
            env_vars[var] = value
    
    return env_vars


def run_command(command: List[str], description: str) -> None:
    """Run a shell command and handle errors."""
    print(f"\n🚀 {description}")
    print(f"Command: {' '.join(command)}")
    
    try:
        result = subprocess.run(command, check=True, capture_output=True, text=True)
        if result.stdout:
            print(result.stdout)
    except subprocess.CalledProcessError as e:
        print(f"Error: {description} failed")
        print(f"Exit code: {e.returncode}")
        if e.stdout:
            print(f"Output: {e.stdout}")
        if e.stderr:
            print(f"Error: {e.stderr}")
        sys.exit(1)


def build_docker_image(project_id: str, service_name: str) -> str:
    """Build Docker image using Cloud Build."""
    image_name = f"gcr.io/{project_id}/{service_name}"
    
    run_command([
        'gcloud', 'builds', 'submit',
        '--tag', image_name,
        '.'
    ], f"Building Docker image: {image_name}")
    
    return image_name



def delete_existing_service(service_name: str, region: str) -> None:
    """
    Delete existing Cloud Run service to prevent environment variable type conflicts.
    This is more aggressive than clearing variables and ensures a completely clean state.
    
    Args:
        service_name: Name of the Cloud Run service
        region: Cloud Run region
    """
    print(f"🗑️ Checking for existing Cloud Run service: {service_name}")
    
    try:
        # Check if service exists
        check_command = [
            'gcloud', 'run', 'services', 'describe', service_name,
            '--region', region,
            '--format', 'value(metadata.name)'
        ]
        
        result = subprocess.run(check_command, check=True, capture_output=True, text=True)
        
        if result.stdout.strip():
            print(f"🗑️ Deleting existing service {service_name} to prevent env var type conflicts...")
            
            delete_command = [
                'gcloud', 'run', 'services', 'delete', service_name,
                '--region', region,
                '--quiet'
            ]
            
            subprocess.run(delete_command, check=True, capture_output=True)
            print("✅ Successfully deleted existing service")
            
            # Add a delay to ensure the deletion is propagated
            import time
            print("⏳ Waiting for service deletion to propagate...")
            time.sleep(5)
        else:
            print("ℹ️  No existing service found (first deployment)")
            
    except subprocess.CalledProcessError:
        # Service doesn't exist or other error
        print("ℹ️  No existing service to delete (first deployment or error checking)")


def deploy_to_cloud_run(env_vars: Dict[str, str], image_name: str) -> None:
    """Deploy application to Cloud Run."""
    project_id = env_vars['GOOGLE_CLOUD_PROJECT']
    service_name = env_vars.get('CLOUD_RUN_SERVICE_NAME', 'requestry-scraper')
    region = env_vars.get('CLOUD_RUN_REGION', 'europe-west2')
    memory = env_vars.get('CLOUD_RUN_MEMORY', '1Gi')
    cpu = env_vars.get('CLOUD_RUN_CPU', '1')
    timeout = env_vars.get('CLOUD_RUN_TIMEOUT', '900')
    concurrency = env_vars.get('CLOUD_RUN_CONCURRENCY', '10')
    secret_name = env_vars.get('SERVICE_ACCOUNT_KEY_SECRET', 'requestry-service-account-key')
    service_account_email = env_vars.get('SERVICE_ACCOUNT_EMAIL')
    
    # Build gcloud run deploy command
    deploy_command = [
        'gcloud', 'run', 'deploy', service_name,
        '--image', image_name,
        '--region', region,
        '--platform', 'managed',
        '--allow-unauthenticated',
        '--memory', memory,
        '--cpu', cpu,
        '--timeout', timeout,
        '--concurrency', concurrency,
        '--max-instances', '10',
        '--min-instances', '0'
    ]
    
    # Set service account if provided
    if service_account_email:
        deploy_command.extend(['--service-account', service_account_email])
    
    # Add environment variables
    env_string_parts = []
    for key, value in env_vars.items():
        if key not in ['CLOUD_RUN_SERVICE_NAME', 'CLOUD_RUN_REGION', 'CLOUD_RUN_MEMORY', 
                       'CLOUD_RUN_CPU', 'CLOUD_RUN_TIMEOUT', 'CLOUD_RUN_CONCURRENCY',
                       'SERVICE_ACCOUNT_KEY_SECRET']:
            # Don't expose sensitive passwords in env vars - use secrets instead
            if key == 'REQUESTRY_PASSWORD':
                continue
            env_string_parts.append(f"{key}={value}")
    
    # Add the credentials path for mounted secret
    env_string_parts.append("GOOGLE_APPLICATION_CREDENTIALS=/etc/secrets/credentials.json")
    
    # Delete existing service to prevent environment variable type conflicts
    delete_existing_service(service_name, region)
    
    # Mount domain-wide delegation service account JSON key as a file
    # This is different from the Cloud Run service account - this is for Google Workspace APIs
    deploy_command.extend([
        '--update-secrets', f'/etc/secrets/credentials.json={secret_name}:latest'
    ])
    
    # Add password as a secret
    password_secret = f"{service_name}-password"
    deploy_command.extend([
        '--update-secrets', f'REQUESTRY_PASSWORD={password_secret}:latest'
    ])
    
    # Add environment variables directly in the initial deployment
    if env_string_parts:
        deploy_command.extend(['--set-env-vars', ','.join(env_string_parts)])
    
    # Deploy the service with all configuration in one step
    print(f"🚀 Deploying Cloud Run service: {service_name}")
    run_command(deploy_command, f"Deploying to Cloud Run service: {service_name}")


def create_secrets(env_vars: Dict[str, str]) -> None:
    """Create or update Google Secret Manager secrets."""
    project_id = env_vars['GOOGLE_CLOUD_PROJECT']
    service_name = env_vars.get('CLOUD_RUN_SERVICE_NAME', 'requestry-scraper')
    secret_name = env_vars.get('SERVICE_ACCOUNT_KEY_SECRET', 'requestry-service-account-key')
    password_secret = f"{service_name}-password"
    
    print(f"\n🔐 Managing secrets for project: {project_id}")
    
    # Check if service account secret exists (for domain-wide delegation)
    print(f"Checking domain-wide delegation service account secret: {secret_name}")
    print("Note: This is the JSON key for Google Workspace domain-wide delegation")
    try:
        subprocess.run([
            'gcloud', 'secrets', 'describe', secret_name,
            '--project', project_id
        ], check=True, capture_output=True)
        print(f"✅ Domain-wide delegation service account secret {secret_name} exists")
    except subprocess.CalledProcessError:
        print(f"❌ Domain-wide delegation service account secret {secret_name} not found")
        print("This is required for Google Sheets and Drive API access with user impersonation.")
        print("Create it manually with your domain-wide delegation service account JSON:")
        print(f"gcloud secrets create {secret_name} --data-file=path/to/domain-delegation-service-account.json")
        print("")
        print("Steps to create domain-wide delegation service account:")
        print("1. Go to Google Cloud Console > IAM & Admin > Service Accounts")
        print("2. Create a new service account (or use existing)")
        print("3. Enable 'Google Workspace Domain-wide Delegation'")
        print("4. Download the JSON key file")
        print("5. Configure delegation in Google Workspace Admin Console")
        print("6. Upload the JSON key to Secret Manager using the command above")
        sys.exit(1)
    
    # Create or update password secret
    password = env_vars['REQUESTRY_PASSWORD']
    print(f"Creating/updating password secret: {password_secret}")
    
    try:
        # Try to create the secret
        subprocess.run([
            'gcloud', 'secrets', 'create', password_secret,
            '--project', project_id
        ], check=True, capture_output=True, input=password, text=True)
        print(f"✅ Created password secret: {password_secret}")
    except subprocess.CalledProcessError:
        # Secret might already exist, try to update it
        try:
            subprocess.run([
                'gcloud', 'secrets', 'versions', 'add', password_secret,
                '--data-file=-',
                '--project', project_id
            ], check=True, capture_output=True, input=password, text=True)
            print(f"✅ Updated password secret: {password_secret}")
        except subprocess.CalledProcessError as e:
            print(f"❌ Failed to create/update password secret: {e}")
            sys.exit(1)


def verify_service_account_permissions(service_account_email: str, project_id: str) -> bool:
    """
    Verify that a service account has the required permissions.
    
    Args:
        service_account_email: Email of the service account to check
        project_id: Google Cloud project ID
        
    Returns:
        True if all permissions are verified, False otherwise
    """
    print(f"\n🔍 Verifying permissions for service account: {service_account_email}")
    
    # Required roles for the service account
    required_roles = [
        'roles/secretmanager.secretAccessor',  # Access secrets
        'roles/logging.logWriter',             # Write logs
        'roles/monitoring.metricWriter',       # Write metrics
    ]
    
    missing_roles = []
    
    # Get current IAM policy
    try:
        result = subprocess.run([
            'gcloud', 'projects', 'get-iam-policy', project_id,
            '--format', 'json'
        ], capture_output=True, text=True, check=True)
        
        import json
        policy = json.loads(result.stdout)
        
        # Check each required role
        for role in required_roles:
            role_found = False
            for binding in policy.get('bindings', []):
                if binding.get('role') == role:
                    members = binding.get('members', [])
                    if f'serviceAccount:{service_account_email}' in members:
                        role_found = True
                        print(f"✅ {role}")
                        break
            
            if not role_found:
                missing_roles.append(role)
                print(f"❌ {role} - MISSING")
        
        return len(missing_roles) == 0
        
    except subprocess.CalledProcessError as e:
        print(f"⚠️  Failed to verify permissions: {e}")
        return False
    except json.JSONDecodeError as e:
        print(f"⚠️  Failed to parse IAM policy: {e}")
        return False


def assign_service_account_permissions(service_account_email: str, project_id: str) -> None:
    """
    Assign required permissions to a service account.
    
    Args:
        service_account_email: Email of the service account
        project_id: Google Cloud project ID
    """
    # Required roles for the service account
    required_roles = [
        'roles/secretmanager.secretAccessor',  # Access secrets
        'roles/logging.logWriter',             # Write logs
        'roles/monitoring.metricWriter',       # Write metrics
    ]
    
    print(f"🔧 Assigning IAM roles to service account: {service_account_email}")
    
    for role in required_roles:
        try:
            run_command([
                'gcloud', 'projects', 'add-iam-policy-binding', project_id,
                '--member', f'serviceAccount:{service_account_email}',
                '--role', role,
                '--quiet'
            ], f"Adding role {role}")
            print(f"✅ Assigned {role}")
        except SystemExit:
            # Role might already be assigned, continue
            print(f"⚠️  Role {role} assignment may have failed (might already exist)")


def create_or_verify_service_account(env_vars: Dict[str, str]) -> str:
    """
    Create or verify service account for Cloud Run with proper permissions.
    
    Note: This handles the Cloud Run service account (for the service to run as).
    This is separate from the domain-wide delegation service account JSON key
    which is stored in Secret Manager for Google Workspace API access.
    """
    project_id = env_vars['GOOGLE_CLOUD_PROJECT']
    service_name = env_vars.get('CLOUD_RUN_SERVICE_NAME', 'requestry-scraper')
    
    # Check if service account email is provided
    provided_sa_email = env_vars.get('SERVICE_ACCOUNT_EMAIL')
    
    if provided_sa_email:
        print(f"\n👤 Using provided service account: {provided_sa_email}")
        
        # Verify the service account exists
        try:
            subprocess.run([
                'gcloud', 'iam', 'service-accounts', 'describe', provided_sa_email,
                '--project', project_id
            ], check=True, capture_output=True)
            print(f"✅ Service account {provided_sa_email} exists")
        except subprocess.CalledProcessError:
            print(f"❌ Service account {provided_sa_email} not found in project {project_id}")
            print("Please ensure the service account exists or remove SERVICE_ACCOUNT_EMAIL to create one automatically")
            sys.exit(1)
        
        # Verify and assign permissions
        if not verify_service_account_permissions(provided_sa_email, project_id):
            print("\n🔧 Missing permissions detected. Attempting to assign required roles...")
            
            non_interactive = env_vars.get('DEPLOYMENT_NON_INTERACTIVE', '').lower() in ('true', '1', 'yes')
            
            if not non_interactive:
                try:
                    response = input("❓ Assign missing IAM roles to the service account? (y/N): ")
                    assign_roles = response.lower() == 'y'
                except EOFError:
                    # Non-interactive environment, assign roles automatically
                    print("Non-interactive environment detected, assigning roles automatically...")
                    assign_roles = True
            else:
                print("Non-interactive mode enabled, assigning roles automatically...")
                assign_roles = True
            
            if assign_roles:
                assign_service_account_permissions(provided_sa_email, project_id)
                # Verify again
                if verify_service_account_permissions(provided_sa_email, project_id):
                    print("✅ All required permissions verified")
                else:
                    print("⚠️  Some permissions may still be missing. Deployment will continue.")
            else:
                print("⚠️  Continuing with potentially insufficient permissions")
        else:
            print("✅ All required permissions verified")
            
        return provided_sa_email
    
    else:
        # Create new service account
        service_account_name = f"{service_name}-sa"
        service_account_email = f"{service_account_name}@{project_id}.iam.gserviceaccount.com"
        
        print(f"\n👤 Creating new service account: {service_account_email}")
        
        # Check if service account exists
        try:
            subprocess.run([
                'gcloud', 'iam', 'service-accounts', 'describe', service_account_email,
                '--project', project_id
            ], check=True, capture_output=True)
            print(f"✅ Service account {service_account_email} already exists")
        except subprocess.CalledProcessError:
            # Create service account
            print(f"Creating service account: {service_account_email}")
            run_command([
                'gcloud', 'iam', 'service-accounts', 'create', service_account_name,
                '--display-name', f'Requestry Cloud Run Service Account',
                '--description', f'Service account for {service_name} Cloud Run service',
                '--project', project_id
            ], f"Creating service account: {service_account_name}")
        
        # Assign permissions
        assign_service_account_permissions(service_account_email, project_id)
        
        return service_account_email


def enable_apis(project_id: str) -> None:
    """Enable required Google Cloud APIs."""
    apis = [
        'run.googleapis.com',
        'cloudbuild.googleapis.com',
        'secretmanager.googleapis.com',
        'sheets.googleapis.com',
        'drive.googleapis.com'
    ]
    
    for api in apis:
        run_command([
            'gcloud', 'services', 'enable', api,
            '--project', project_id
        ], f"Enabling API: {api}")


def main():
    """Main deployment function."""
    print("🌟 Requestry Cloud Run Deployment Script")
    print("=" * 50)
    
    # Load environment variables
    env_vars = load_environment_variables()
    project_id = env_vars['GOOGLE_CLOUD_PROJECT']
    service_name = env_vars.get('CLOUD_RUN_SERVICE_NAME', 'requestry-scraper')
    
    print(f"📋 Deployment Configuration:")
    print(f"  Project: {project_id}")
    print(f"  Service: {service_name}")
    print(f"  Region: {env_vars.get('CLOUD_RUN_REGION', 'europe-west2')}")
    print(f"  Memory: {env_vars.get('CLOUD_RUN_MEMORY', '1Gi')}")
    print(f"  CPU: {env_vars.get('CLOUD_RUN_CPU', '1')}")
    
    # Confirm deployment
    non_interactive = env_vars.get('DEPLOYMENT_NON_INTERACTIVE', '').lower() in ('true', '1', 'yes')
    
    if not non_interactive:
        try:
            response = input("\n❓ Proceed with deployment? (y/N): ")
            if response.lower() != 'y':
                print("Deployment cancelled.")
                sys.exit(0)
        except EOFError:
            # Non-interactive environment, proceed automatically
            print("Non-interactive environment detected, proceeding with deployment...")
            pass
    else:
        print("Non-interactive mode enabled, proceeding with deployment...")
    
    try:
        # Enable required APIs
        enable_apis(project_id)
        
        # Create or verify service account with proper permissions
        service_account_email = create_or_verify_service_account(env_vars)
        env_vars['SERVICE_ACCOUNT_EMAIL'] = service_account_email
        
        # Create/update secrets
        create_secrets(env_vars)
        
        # Build Docker image
        image_name = build_docker_image(project_id, service_name)
        
        # Deploy to Cloud Run
        deploy_to_cloud_run(env_vars, image_name)
        
        # Get service URL
        result = subprocess.run([
            'gcloud', 'run', 'services', 'describe', service_name,
            '--region', env_vars.get('CLOUD_RUN_REGION', 'europe-west2'),
            '--format', 'value(status.url)'
        ], capture_output=True, text=True, check=True)
        
        service_url = result.stdout.strip()
        
        print("\n🎉 Deployment completed successfully!")
        print(f"🌐 Service URL: {service_url}")
        print(f"🔧 Configuration form: {service_url}")
        print(f"❤️ Health check: {service_url}/health")
        
        print("\n📝 Next Steps:")
        print("1. Visit the service URL to access the web interface")
        print("2. Configure scheduler jobs for automated runs:")
        print(f"   gcloud scheduler jobs create http requestry-daily \\")
        print(f"     --schedule='0 9 * * *' \\")
        print(f"     --uri='{service_url}' \\")
        print(f"     --http-method=POST \\")
        print(f"     --time-zone='Europe/London'")
        
    except KeyboardInterrupt:
        print("\n\n❌ Deployment interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Deployment failed: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()