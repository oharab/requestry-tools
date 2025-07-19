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

# Copy credentials file
COPY requestry-credentials.json ./requestry-credentials.json

# Set environment variables
ENV GOOGLE_SHEETS_CREDENTIALS_PATH=/app/requestry-credentials.json
ENV PYTHONUNBUFFERED=1
ENV PORT=8080

# Command to run the web service
CMD ["python", "-c", "from requestry.web_service import run_server; run_server()"]