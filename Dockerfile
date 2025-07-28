FROM python:3.13-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy and install Python dependencies
COPY pyproject.toml ./
COPY src/ ./src/
RUN pip install --no-cache-dir -e .

# Set environment variables for Cloud Run
ENV PYTHONUNBUFFERED=1
ENV PORT=8080

# Default command runs the web service for Cloud Run
# The web service converts environment variables to CLI arguments internally
CMD ["python", "-c", "from requestry.web_service import run_server; run_server()"]

# For direct CLI usage (not through web service):
# docker run image requestry --url ... --username ... --password ... --credentials-file ...