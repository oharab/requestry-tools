"""
Web service wrapper for Cloud Run deployment.
"""
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
import json
import threading
import time
from loguru import logger

from .app import main as requestry_main


class RequestryHandler(BaseHTTPRequestHandler):
    """HTTP request handler for the Requestry scraper."""
    
    def do_GET(self):
        """Handle GET requests."""
        parsed_path = urlparse(self.path)
        
        if parsed_path.path == '/health':
            # Health check endpoint
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'status': 'healthy'}).encode())
        elif parsed_path.path == '/':
            # Root endpoint - show service info
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({
                'service': 'Requestry Scraper',
                'status': 'ready',
                'endpoints': {
                    'POST /': 'Run scraper',
                    'GET /health': 'Health check'
                }
            }).encode())
        else:
            self.send_response(404)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'error': 'Not found'}).encode())
    
    def do_POST(self):
        """Handle POST requests to run the scraper."""
        try:
            # Parse query parameters for scraper options
            parsed_path = urlparse(self.path)
            query_params = parse_qs(parsed_path.query)
            
            # Build sys.argv for the scraper
            original_argv = sys.argv
            sys.argv = ['requestry']
            
            # Add Google Sheets mode by default in cloud environment
            sys.argv.append('--google-sheets')
            
            # Add workers parameter
            workers = query_params.get('workers', ['3'])[0]
            sys.argv.extend(['--workers', workers])
            
            # Add event ID if specified
            if 'event_id' in query_params:
                sys.argv.extend(['--event-id', query_params['event_id'][0]])
            
            # Add dry run if specified
            if 'dry_run' in query_params:
                sys.argv.append('--dry-run')
            
            # Add log level if specified
            log_level = query_params.get('log_level', ['INFO'])[0]
            sys.argv.extend(['--log-level', log_level])
            
            logger.info(f"Running scraper with args: {sys.argv}")
            
            # Run the scraper
            requestry_main()
            
            # Send success response
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({
                'status': 'success',
                'message': 'Scraper completed successfully'
            }).encode())
            
        except Exception as e:
            logger.error(f"Scraper failed: {e}")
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
    
    def log_message(self, format, *args):
        """Override to use loguru instead of default logging."""
        logger.info(f"{self.address_string()} - {format % args}")


def run_server():
    """Run the HTTP server."""
    port = int(os.environ.get('PORT', 8080))
    
    logger.info(f"Starting Requestry web service on port {port}")
    
    server = HTTPServer(('', port), RequestryHandler)
    
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down server...")
        server.shutdown()


if __name__ == '__main__':
    run_server()