"""
Dockerfile for Feature Extraction Pipeline
PySpark Structured Streaming for real-time feature engineering
"""
FROM bitnami/spark:3.4.0

# Set working directory
WORKDIR /app

# Install additional Python dependencies
USER root
RUN apt-get update && apt-get install -y \
    python3-pip \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements file
COPY docker/feature-extraction/requirements.txt /app/requirements.txt

# Install Python dependencies
RUN pip3 install --no-cache-dir --upgrade pip && \
    pip3 install --no-cache-dir -r requirements.txt

# Copy application code
COPY pipelines/ /app/pipelines/
COPY models/ /app/models/
COPY config/ /app/config/

# Set Spark configuration
ENV SPARK_HOME=/opt/bitnami/spark
ENV PYSPARK_PYTHON=python3
ENV PYSPARK_DRIVER_PYTHON=python3

# Create necessary directories
RUN mkdir -p /app/logs /tmp/checkpoint

# Run the feature extraction pipeline
CMD ["python3", "pipelines/feature_extraction.py"]