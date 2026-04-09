#!/bin/bash
# Run Requestry with Google Cloud emulators for offline development

set -e

# Script directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

echo "🚀 Starting Requestry with Google Cloud emulators"
echo "Project root: $PROJECT_ROOT"

# Start emulators in background
echo "📦 Starting emulators..."
python3 "$SCRIPT_DIR/start_emulators.py" --monitor &
EMULATOR_PID=$!

# Wait for emulators to start
echo "⏳ Waiting for emulators to initialize..."
sleep 5

# Set emulator environment variables
export USE_CLOUD_EMULATORS=true
export REQUESTRY_EMULATOR_MODE=true
export GOOGLE_CLOUD_PROJECT=emulator-project

# Check for existing emulator environment variables
if [ -f "$PROJECT_ROOT/emulator_data/emulator_pids.txt" ]; then
    echo "🔧 Setting emulator environment variables..."
    
    # Set common emulator environment variables
    export DATASTORE_EMULATOR_HOST=localhost:8081
    export FIRESTORE_EMULATOR_HOST=localhost:8080
    export PUBSUB_EMULATOR_HOST=localhost:8085
    
    echo "  USE_CLOUD_EMULATORS=$USE_CLOUD_EMULATORS"
    echo "  GOOGLE_CLOUD_PROJECT=$GOOGLE_CLOUD_PROJECT"
    echo "  DATASTORE_EMULATOR_HOST=$DATASTORE_EMULATOR_HOST"
    echo "  FIRESTORE_EMULATOR_HOST=$FIRESTORE_EMULATOR_HOST"
    echo "  PUBSUB_EMULATOR_HOST=$PUBSUB_EMULATOR_HOST"
fi

# Function to cleanup on exit
cleanup() {
    echo ""
    echo "🧹 Cleaning up..."
    if [ ! -z "$EMULATOR_PID" ]; then
        echo "Stopping emulators..."
        kill $EMULATOR_PID 2>/dev/null || true
        python3 "$SCRIPT_DIR/start_emulators.py" --stop
    fi
    echo "✅ Cleanup completed"
}

# Setup trap for cleanup
trap cleanup EXIT INT TERM

# Change to project root
cd "$PROJECT_ROOT"

# Run the application with emulator environment
echo ""
echo "🎯 Running Requestry in emulator mode..."
echo "📁 Working directory: $(pwd)"
echo ""

# Check if arguments were provided
if [ $# -eq 0 ]; then
    echo "Usage: $0 [requestry arguments]"
    echo ""
    echo "Example:"
    echo "  $0 --url https://example.com --username user --password pass --log-level DEBUG"
    echo ""
    echo "The script will automatically configure emulator mode."
    echo "Press Ctrl+C to stop the application and emulators."
    echo ""
    
    # Wait for user input or signal
    echo "⏳ Emulators are running. Press Ctrl+C to stop."
    wait $EMULATOR_PID
else
    # Run the application with provided arguments
    echo "Running: uv run requestry $@"
    echo ""
    
    # Execute the command
    uv run requestry "$@"
fi