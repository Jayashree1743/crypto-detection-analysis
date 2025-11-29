"""
Dockerfile for Model Training Service
ML model training and experiment tracking
"""
FROM python:3.9-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements file
COPY docker/model-training/requirements.txt /app/requirements.txt

# Install Python dependencies
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY models/ /app/models/
COPY config/ /app/config/
COPY pipelines/ /app/pipelines/

# Create necessary directories
RUN mkdir -p /app/models /app/logs /app/data

# Run model training
CMD ["python", "models/train_models.py"]