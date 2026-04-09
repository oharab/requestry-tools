#!/usr/bin/env python3
"""
Script to start Google Cloud emulators for local development.

This script starts the necessary Google Cloud emulators and configures the environment
for offline development and debugging of the Requestry application.
"""

import os
import sys
import time
import signal
import subprocess
import logging
from pathlib import Path
from typing import Dict, List, Optional

# Add the src directory to the path so we can import our modules
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from requestry.emulators import EmulatorManager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class EmulatorController:
    """Controls Google Cloud emulators for local development."""
    
    def __init__(self):
        self.emulator_manager = EmulatorManager()
        self.processes: Dict[str, subprocess.Popen] = {}
        self.data_dir = Path("./emulator_data")
        self.data_dir.mkdir(exist_ok=True)
        
        # PID file to track running emulators
        self.pid_file = self.data_dir / "emulator_pids.txt"
        
    def check_gcloud_installed(self) -> bool:
        """Check if gcloud CLI is installed."""
        try:
            result = subprocess.run(
                ["gcloud", "--version"], 
                capture_output=True, 
                text=True, 
                timeout=10
            )
            if result.returncode == 0:
                logger.info("Google Cloud SDK is installed")
                return True
            else:
                logger.error("Google Cloud SDK is installed but not working properly")
                return False
        except (subprocess.SubprocessError, FileNotFoundError):
            logger.error("Google Cloud SDK is not installed or not in PATH")
            logger.error("Please install gcloud CLI: https://cloud.google.com/sdk/docs/install")
            return False
    
    def start_emulator(self, emulator_type: str, port: int, extra_args: List[str] = None) -> bool:
        """
        Start a specific emulator.
        
        Args:
            emulator_type: Type of emulator (datastore, firestore, etc.)
            port: Port to run the emulator on
            extra_args: Additional command line arguments
            
        Returns:
            True if started successfully, False otherwise
        """
        if extra_args is None:
            extra_args = []
        
        # Check if port is available
        if not self.emulator_manager.is_port_available(port):
            logger.warning(f"Port {port} is already in use, finding alternative")
            port = self.emulator_manager.find_available_port(port)
            logger.info(f"Using alternative port: {port}")
        
        # Build command based on emulator type
        if emulator_type == "datastore":
            cmd = [
                "gcloud", "beta", "emulators", "datastore", "start",
                "--host-port", f"localhost:{port}",
                "--data-dir", str(self.data_dir / "datastore"),
                "--no-store-on-disk"
            ] + extra_args
            
        elif emulator_type == "firestore":
            cmd = [
                "gcloud", "beta", "emulators", "firestore", "start",
                "--host-port", f"localhost:{port}",
                "--rules", str(Path(__file__).parent / "firestore.rules")
            ] + extra_args
            
        elif emulator_type == "pubsub":
            cmd = [
                "gcloud", "beta", "emulators", "pubsub", "start",
                "--host-port", f"localhost:{port}",
                "--data-dir", str(self.data_dir / "pubsub")
            ] + extra_args
            
        else:
            logger.error(f"Unsupported emulator type: {emulator_type}")
            return False
        
        try:
            logger.info(f"Starting {emulator_type} emulator on port {port}")
            logger.debug(f"Command: {' '.join(cmd)}")
            
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True
            )
            
            # Wait a bit to see if the process starts successfully
            time.sleep(2)
            
            if process.poll() is None:
                self.processes[emulator_type] = process
                
                # Set environment variable
                env_var = f"{emulator_type.upper()}_EMULATOR_HOST"
                os.environ[env_var] = f"localhost:{port}"
                
                logger.info(f"✅ {emulator_type} emulator started successfully (PID: {process.pid})")
                logger.info(f"Environment variable: {env_var}=localhost:{port}")
                
                return True
            else:
                logger.error(f"❌ {emulator_type} emulator failed to start")
                stdout, stderr = process.communicate()
                if stdout:
                    logger.error(f"Output: {stdout}")
                return False
                
        except Exception as e:
            logger.error(f"Failed to start {emulator_type} emulator: {e}")
            return False
    
    def start_all_emulators(self) -> bool:
        """Start all supported emulators."""
        logger.info("🚀 Starting Google Cloud emulators for local development")
        
        if not self.check_gcloud_installed():
            return False
        
        success_count = 0
        total_count = 0
        
        # Start Datastore emulator
        total_count += 1
        if self.start_emulator("datastore", 8081):
            success_count += 1
        
        # Start Firestore emulator
        total_count += 1
        if self.start_emulator("firestore", 8080):
            success_count += 1
        
        # Start Pub/Sub emulator
        total_count += 1
        if self.start_emulator("pubsub", 8085):
            success_count += 1
        
        # Save PIDs to file
        self.save_pids()
        
        # Set environment for emulator mode
        os.environ["USE_CLOUD_EMULATORS"] = "true"
        os.environ["GOOGLE_CLOUD_PROJECT"] = "emulator-project"
        
        logger.info(f"📊 Started {success_count}/{total_count} emulators successfully")
        
        if success_count > 0:
            logger.info("🎯 Emulator environment is ready!")
            logger.info("Environment variables set:")
            for key, value in os.environ.items():
                if "EMULATOR" in key or key in ["USE_CLOUD_EMULATORS", "GOOGLE_CLOUD_PROJECT"]:
                    logger.info(f"  {key}={value}")
            
            logger.info("\n" + "="*60)
            logger.info("🔧 To use emulators in your application:")
            logger.info("export USE_CLOUD_EMULATORS=true")
            logger.info("export GOOGLE_CLOUD_PROJECT=emulator-project")
            for emulator_type in self.processes.keys():
                env_var = f"{emulator_type.upper()}_EMULATOR_HOST"
                logger.info(f"export {env_var}={os.environ.get(env_var)}")
            logger.info("="*60)
            
            return True
        else:
            logger.error("❌ Failed to start any emulators")
            return False
    
    def save_pids(self):
        """Save process PIDs to file for cleanup."""
        with open(self.pid_file, 'w') as f:
            for emulator_type, process in self.processes.items():
                f.write(f"{emulator_type}:{process.pid}\n")
        logger.debug(f"Saved PIDs to {self.pid_file}")
    
    def stop_all_emulators(self):
        """Stop all running emulators."""
        logger.info("🛑 Stopping all emulators")
        
        for emulator_type, process in self.processes.items():
            try:
                logger.info(f"Stopping {emulator_type} emulator (PID: {process.pid})")
                process.terminate()
                
                # Wait for graceful shutdown
                try:
                    process.wait(timeout=5)
                    logger.info(f"✅ {emulator_type} emulator stopped gracefully")
                except subprocess.TimeoutExpired:
                    logger.warning(f"Force killing {emulator_type} emulator")
                    process.kill()
                    process.wait()
                    logger.info(f"🔪 {emulator_type} emulator force stopped")
                    
            except Exception as e:
                logger.error(f"Error stopping {emulator_type} emulator: {e}")
        
        # Clean up PID file
        if self.pid_file.exists():
            self.pid_file.unlink()
        
        # Clean up environment variables
        emulator_vars = [key for key in os.environ.keys() if "EMULATOR" in key]
        for var in emulator_vars:
            del os.environ[var]
        
        if "USE_CLOUD_EMULATORS" in os.environ:
            del os.environ["USE_CLOUD_EMULATORS"]
        
        logger.info("🧹 Cleanup completed")
    
    def setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown."""
        def signal_handler(signum, frame):
            logger.info(f"Received signal {signum}, shutting down emulators...")
            self.stop_all_emulators()
            sys.exit(0)
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    
    def monitor_emulators(self):
        """Monitor running emulators and restart if they fail."""
        logger.info("👀 Monitoring emulators (Ctrl+C to stop)")
        
        try:
            while True:
                time.sleep(5)
                
                # Check if any processes have died
                for emulator_type, process in list(self.processes.items()):
                    if process.poll() is not None:
                        logger.warning(f"⚠️  {emulator_type} emulator has stopped unexpectedly")
                        # Optionally restart the emulator here
                        del self.processes[emulator_type]
                
                if not self.processes:
                    logger.error("All emulators have stopped")
                    break
                    
        except KeyboardInterrupt:
            logger.info("Monitoring stopped by user")


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Start Google Cloud emulators for local development")
    parser.add_argument("--monitor", action="store_true", 
                       help="Monitor emulators and keep them running")
    parser.add_argument("--stop", action="store_true", 
                       help="Stop all running emulators")
    parser.add_argument("--datastore-only", action="store_true",
                       help="Start only Datastore emulator")
    parser.add_argument("--firestore-only", action="store_true", 
                       help="Start only Firestore emulator")
    parser.add_argument("--pubsub-only", action="store_true",
                       help="Start only Pub/Sub emulator")
    
    args = parser.parse_args()
    
    controller = EmulatorController()
    controller.setup_signal_handlers()
    
    if args.stop:
        # Try to stop emulators using saved PIDs
        if controller.pid_file.exists():
            with open(controller.pid_file, 'r') as f:
                for line in f:
                    if ':' in line:
                        emulator_type, pid_str = line.strip().split(':', 1)
                        try:
                            pid = int(pid_str)
                            os.kill(pid, signal.SIGTERM)
                            logger.info(f"Stopped {emulator_type} emulator (PID: {pid})")
                        except (ValueError, ProcessLookupError) as e:
                            logger.debug(f"Could not stop {emulator_type}: {e}")
            controller.pid_file.unlink()
        logger.info("Stop command completed")
        return
    
    # Start specific emulators
    if args.datastore_only:
        success = controller.start_emulator("datastore", 8081)
    elif args.firestore_only:
        success = controller.start_emulator("firestore", 8080)
    elif args.pubsub_only:
        success = controller.start_emulator("pubsub", 8085)
    else:
        success = controller.start_all_emulators()
    
    if not success:
        sys.exit(1)
    
    # Monitor if requested
    if args.monitor:
        controller.monitor_emulators()
    else:
        logger.info("✨ Emulators started successfully!")
        logger.info("Use --monitor to keep them running, or --stop to stop them")


if __name__ == "__main__":
    main()