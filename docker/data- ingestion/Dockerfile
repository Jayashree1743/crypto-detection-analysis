"""
Dockerfile for Data Ingestion Service
WebSocket connections to cryptocurrency exchanges for real-time data collection
"""
FROM python:3.9-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    curl \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements file
COPY docker/data-ingestion/requirements.txt /app/requirements.txt

# Install Python dependencies
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY pipelines/ /app/pipelines/
COPY config/ /app/config/

# Create necessary directories
RUN mkdir -p /app/logs

# Run the data ingestion service
CMD ["python", "pipelines/data_ingestion.py"]