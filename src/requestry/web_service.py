"""
Web service wrapper for Cloud Run deployment.
"""
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
import json
import logging
import traceback

from .app import main as requestry_main
from .utils import configure_logger

# Get logger for this module
logger = logging.getLogger(__name__)


class RequestryHandler(BaseHTTPRequestHandler):
    """HTTP request handler for the Requestry scraper."""
    
    def do_GET(self):
        """Handle GET requests."""
        parsed_path = urlparse(self.path)
        
        logger.info("GET request", extra={
            "path": parsed_path.path,
            "client_ip": self.client_address[0],
            "user_agent": self.headers.get('User-Agent', 'Unknown')
        })
        
        if parsed_path.path == '/health':
            # Health check endpoint
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'status': 'healthy'}).encode())
        elif parsed_path.path == '/':
            # Root endpoint - show configuration form
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            html_form = self._generate_config_form()
            self.wfile.write(html_form.encode())
        else:
            self.send_response(404)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'error': 'Not found'}).encode())
    
    def do_POST(self):
        """Handle POST requests to run the scraper."""
        # Store original argv before any processing
        original_argv = sys.argv
        try:
            # Get content length and read form data
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length).decode('utf-8')
            
            # Parse form data or query parameters
            parsed_path = urlparse(self.path)
            
            if content_length > 0:
                # Form data from POST body
                form_params = parse_qs(post_data)
                params = {k: v[0] if len(v) == 1 else v for k, v in form_params.items()}
            else:
                # Fallback to query parameters for backward compatibility
                query_params = parse_qs(parsed_path.query)
                params = {k: v[0] if len(v) == 1 else v for k, v in query_params.items()}
            
            # Log the incoming request with context
            logger.info("POST request to run scraper", extra={
                "client_ip": self.client_address[0],
                "user_agent": self.headers.get('User-Agent', 'Unknown'),
                "form_params": {k: "***" if k == "password" else v for k, v in params.items()}
            })
            
            # Build sys.argv for the scraper with required arguments
            sys.argv = ['requestry']
            
            # Required arguments - from form data or environment variables as fallback
            url = params.get('url') or os.getenv('REQUESTRY_URL')
            username = params.get('username') or os.getenv('REQUESTRY_USERNAME')
            password = params.get('password') or os.getenv('REQUESTRY_PASSWORD')
            credentials_file = os.getenv('GOOGLE_APPLICATION_CREDENTIALS', '/etc/secrets/credentials.json')
            
            if not url or not username or not password:
                raise ValueError("Missing required parameters: url, username, password")
            
            sys.argv.extend(['--url', url])
            sys.argv.extend(['--username', username])
            sys.argv.extend(['--password', password])
            sys.argv.extend(['--credentials-file', credentials_file])
            
            # Optional Google Cloud configuration from form data or environment
            drive_folder_id = params.get('drive_folder_id') or os.getenv('GOOGLE_DRIVE_FOLDER_ID')
            if drive_folder_id:
                sys.argv.extend(['--drive-folder-id', drive_folder_id])
            
            user_impersonate = params.get('user_impersonate') or os.getenv('GOOGLE_USER_IMPERSONATE')
            if user_impersonate:
                sys.argv.extend(['--user-impersonate', user_impersonate])
            
            cloud_project = os.getenv('GOOGLE_CLOUD_PROJECT')
            if cloud_project:
                sys.argv.extend(['--cloud-project', cloud_project])
            
            sheets_title = params.get('sheets_title') or os.getenv('GOOGLE_SHEETS_TITLE', 'Requestry_Data')
            sys.argv.extend(['--sheets-title', sheets_title])
            
            
            # Form/query parameter options
            workers = params.get('workers', '10')
            sys.argv.extend(['--workers', workers])
            
            # Add event ID if specified
            if 'event_id' in params and params['event_id']:
                sys.argv.extend(['--event-id', params['event_id']])
            
            
            # Add log level if specified
            log_level = params.get('log_level', 'DEBUG')
            sys.argv.extend(['--log-level', log_level])
            
            # Add diff tracking options
            if 'disable_diff_tracking' in params:
                sys.argv.append('--disable-diff-tracking')
            
            if 'disable_field_level_tracking' in params:
                sys.argv.append('--disable-field-level-tracking')
            
            logger.info("Starting scraper execution", extra={
                "scraper_args": [arg for arg in sys.argv if arg != password],  # Hide password from logs
                "workers": workers,
                "event_id": params.get('event_id'),
                "log_level": log_level
            })
            
            # Run the scraper
            requestry_main()
            
            logger.info("Scraper execution completed successfully")
            
            # Send success response
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({
                'status': 'success',
                'message': 'Scraper completed successfully'
            }).encode())
            
        except Exception as e:
            logger.error("Scraper execution failed", extra={
                "error": str(e),
                "error_type": type(e).__name__,
                "client_ip": self.client_address[0]
            })
            self.send_response(500)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({
                'status': 'error',
                'message': str(e)
            }).encode())
        finally:
            # Restore original argv
            sys.argv = original_argv
    
    def _generate_config_form(self) -> str:
        """Generate HTML form for configuring and running the scraper."""
        # Get current environment variable values as defaults
        current_url = os.getenv('REQUESTRY_URL', 'https://requestryadmin.barnsley.gov.uk/')
        current_username = os.getenv('REQUESTRY_USERNAME', '')
        current_drive_folder = os.getenv('GOOGLE_DRIVE_FOLDER_ID', '')
        current_user_impersonate = os.getenv('GOOGLE_USER_IMPERSONATE', '')
        current_sheets_title = os.getenv('GOOGLE_SHEETS_TITLE', 'Requestry_Data')
        
        return f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Requestry Scraper - Configuration</title>
    <style>
        body {{ font-family: Arial, sans-serif; max-width: 800px; margin: 40px auto; padding: 20px; background-color: #f5f5f5; }}
        .container {{ background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
        h1 {{ color: #333; text-align: center; margin-bottom: 30px; }}
        .form-group {{ margin-bottom: 20px; }}
        label {{ display: block; margin-bottom: 5px; font-weight: bold; color: #555; }}
        input, select {{ width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 4px; font-size: 14px; }}
        input:focus, select:focus {{ border-color: #4CAF50; outline: none; }}
        .required {{ color: #e74c3c; }}
        .form-row {{ display: flex; gap: 20px; }}
        .form-row .form-group {{ flex: 1; }}
        .checkbox-group {{ display: flex; align-items: center; gap: 10px; }}
        .checkbox-group input {{ width: auto; }}
        button {{ background-color: #4CAF50; color: white; padding: 12px 30px; border: none; border-radius: 4px; cursor: pointer; font-size: 16px; width: 100%; margin-top: 20px; }}
        button:hover {{ background-color: #45a049; }}
        .help-text {{ font-size: 12px; color: #666; margin-top: 5px; }}
        .status {{ margin-top: 20px; padding: 10px; border-radius: 4px; display: none; }}
        .status.success {{ background-color: #d4edda; color: #155724; border: 1px solid #c3e6cb; }}
        .status.error {{ background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>🤖 Requestry Scraper</h1>
        <form id="scraperForm" method="post" action="/">
            
            <h3>🔐 Authentication Settings</h3>
            <div class="form-group">
                <label for="url">Requestry URL <span class="required">*</span></label>
                <input type="url" id="url" name="url" value="{current_url}" required>
                <div class="help-text">The base URL for the Requestry admin system</div>
            </div>
            
            <div class="form-row">
                <div class="form-group">
                    <label for="username">Username <span class="required">*</span></label>
                    <input type="text" id="username" name="username" value="{current_username}" required>
                </div>
                <div class="form-group">
                    <label for="password">Password <span class="required">*</span></label>
                    <input type="password" id="password" name="password" required>
                    <div class="help-text">Password will not be stored or logged</div>
                </div>
            </div>
            
            <h3>☁️ Google Cloud Settings</h3>
            <div class="form-group">
                <label for="drive_folder_id">Google Drive Folder ID</label>
                <input type="text" id="drive_folder_id" name="drive_folder_id" value="{current_drive_folder}">
                <div class="help-text">Optional: Folder ID where Google Sheets will be created</div>
            </div>
            
            <div class="form-row">
                <div class="form-group">
                    <label for="user_impersonate">User Impersonate Email</label>
                    <input type="email" id="user_impersonate" name="user_impersonate" value="{current_user_impersonate}">
                    <div class="help-text">Google Workspace user email for file ownership</div>
                </div>
                <div class="form-group">
                    <label for="sheets_title">Google Sheets Title</label>
                    <input type="text" id="sheets_title" name="sheets_title" value="{current_sheets_title}">
                </div>
            </div>
            
            <h3>⚙️ Scraper Options</h3>
            <div class="form-row">
                <div class="form-group">
                    <label for="workers">Concurrent Workers</label>
                    <select id="workers" name="workers">
                        <option value="1">1 (Synchronous)</option>
                        <option value="3">3 Workers</option>
                        <option value="5" selected>5 Workers (Default)</option>
                        <option value="8">8 Workers</option>
                        <option value="10">10 Workers</option>
                    </select>
                </div>
                <div class="form-group">
                    <label for="log_level">Log Level</label>
                    <select id="log_level" name="log_level">
                        <option value="ERROR">ERROR</option>
                        <option value="WARNING">WARNING</option>
                        <option value="INFO" selected>INFO</option>
                        <option value="DEBUG">DEBUG</option>
                    </select>
                </div>
            </div>
            
            <div class="form-row">
                <div class="form-group">
                    <label for="event_id">Event ID (Optional)</label>
                    <input type="number" id="event_id" name="event_id" placeholder="Leave empty for all events">
                    <div class="help-text">Process only specific event ID for testing</div>
                </div>
            </div>
            
            <h3>📊 Data Tracking Options</h3>
            <div class="form-row">
                <div class="form-group">
                    <div class="checkbox-group">
                        <input type="checkbox" id="disable_diff_tracking" name="disable_diff_tracking">
                        <label for="disable_diff_tracking">Disable Diff Tracking</label>
                    </div>
                </div>
                <div class="form-group">
                    <div class="checkbox-group">
                        <input type="checkbox" id="disable_field_level_tracking" name="disable_field_level_tracking">
                        <label for="disable_field_level_tracking">Disable Field-Level Tracking</label>
                    </div>
                </div>
            </div>
            
            <button type="submit" id="submitBtn">🚀 Run Scraper</button>
        </form>
        
        <div id="status" class="status"></div>
    </div>
    
    <script>
        document.getElementById('scraperForm').addEventListener('submit', async function(e) {{
            e.preventDefault();
            
            const submitBtn = document.getElementById('submitBtn');
            const status = document.getElementById('status');
            
            // Update button state
            submitBtn.textContent = '⏳ Running Scraper...';
            submitBtn.disabled = true;
            status.style.display = 'none';
            
            try {{
                const formData = new FormData(this);
                const response = await fetch('/', {{
                    method: 'POST',
                    body: formData
                }});
                
                const result = await response.json();
                
                if (response.ok) {{
                    status.className = 'status success';
                    status.textContent = '✅ Scraper completed successfully! ' + (result.message || '');
                    if (result.spreadsheet_url) {{
                        status.innerHTML += '<br><a href="' + result.spreadsheet_url + '" target="_blank">📊 View Google Sheets</a>';
                    }}
                }} else {{
                    status.className = 'status error';
                    status.textContent = '❌ Error: ' + (result.message || 'Unknown error occurred');
                }}
            }} catch (error) {{
                status.className = 'status error';
                status.textContent = '❌ Network error: ' + error.message;
            }} finally {{
                submitBtn.textContent = '🚀 Run Scraper';
                submitBtn.disabled = false;
                status.style.display = 'block';
            }}
        }});
    </script>
</body>
</html>
"""
    
    def log_message(self, format, *args):
        """Override to use our logging instead of default logging."""
        logger.info("%s - %s", self.address_string(), format % args)


def run_server():
    """Run the HTTP server."""
    try:
        # Configure logging for Cloud Run environment
        configure_logger("INFO")
        
        port = int(os.environ.get('PORT', 8080))
        
        print(f"Starting Requestry web service on port {port}")  # Use print for startup
        logger.info(f"Starting Requestry web service on port {port}")
        
        server = HTTPServer(('', port), RequestryHandler)
        
        print(f"Server listening on port {port}")  # Confirm server is ready
        logger.info("Server started successfully and ready to accept connections")
        
        server.serve_forever()
        
    except Exception as e:
        print(f"Failed to start server: {e}")  # Use print for critical startup errors
        if 'logger' in locals():
            logger.error(f"Failed to start server: {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("Shutting down server...")
        if 'logger' in locals():
            logger.info("Shutting down server...")
        if 'server' in locals():
            server.shutdown()


if __name__ == '__main__':
    run_server()