Deployment Guide

Real-Time Cryptocurrency Market Manipulation Detection System

Overview

This guide provides step-by-step instructions for deploying the comprehensive crypto manipulation detection system in production environments.

Architecture Components

Core Services


    Data Ingestion: WebSocket connections to exchanges

    Streaming Processing: PySpark Structured Streaming with Kafka

    ML Pipeline: Real-time manipulation detection models

    API Service: FastAPI-based REST API

    Monitoring: Prometheus + Grafana for observability

    Storage: PostgreSQL, Redis, and S3 for data persistence


Technology Stack


    Containerization: Docker & Docker Compose

    Streaming: Apache Kafka + PySpark

    ML: Scikit-learn, XGBoost, Isolation Forest

    API: FastAPI + Uvicorn

    Monitoring: Prometheus, Grafana

    Database: PostgreSQL + Redis + S3


Prerequisites

System Requirements


    CPU: 8+ cores recommended

    Memory: 16GB+ RAM recommended

    Storage: 100GB+ SSD for data and models

    Network: High-bandwidth internet for exchange data


Software Requirements


    Docker 20.10+

    Docker Compose 2.0+

    Python 3.9+ (for local development)

    Git


Exchange API Keys (Optional)

For production data ingestion, obtain API credentials from:


    Binance API: https://www.binance.com/en/my/settings/api-management

    Coinbase Pro API: https://pro.coinbase.com/profile/api

    Kraken API: https://www.kraken.com/u/security/api


Deployment Options

Option 1: Docker Compose (Recommended for Development/Testing)

    1.
    Clone the repository

    bash

git clone <repository-url>
cd crypto-manipulation-detector

2.
Configure environment variables

bash

cp .env.example .env
# Edit .env with your configuration

3.
Start all services

bash

docker-compose up -d

4.
Verify deployment

bash

    # Check service status
    docker-compose ps

    # View logs
    docker-compose logs -f api-server

    5.
    Access dashboard

        Web Dashboard: http://localhost:3000

        API Documentation: http://localhost:8000/docs

        MLflow UI: http://localhost:5000


Option 2: Kubernetes (Recommended for Production)

    1.
    Create namespace

    bash

kubectl create namespace crypto-manipulation

2.
Apply configurations

bash

kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/secrets.yaml
kubectl apply -f k8s/postgres.yaml
kubectl apply -f k8s/redis.yaml
kubectl apply -f k8s/kafka.yaml
kubectl apply -f k8s/mlflow.yaml
kubectl apply -f k8s/api-server.yaml
kubectl apply -f k8s/monitoring.yaml

3.
Check deployment status

bash

    kubectl get pods -n crypto-manipulation
    kubectl get services -n crypto-manipulation


Environment Configuration

Required Environment Variables

Database Configuration

bash

DATABASE_HOST=postgres
DATABASE_PORT=5432
DATABASE_NAME=crypto_manipulation
DATABASE_USER=postgres
DATABASE_PASSWORD=your_secure_password


Redis Configuration

bash

REDIS_HOST=redis
REDIS_PORT=6379
REDIS_PASSWORD=your_redis_password


MLflow Configuration

bash

MLFLOW_TRACKING_URI=http://mlflow:5000
MLFLOW_DEFAULT_ARTIFACT_ROOT=s3://your-bucket/mlflow
AWS_ACCESS_KEY_ID=your_aws_key
AWS_SECRET_ACCESS_KEY=your_aws_secret


Exchange API Configuration (Optional)

bash

BINANCE_API_KEY=your_binance_api_key
BINANCE_API_SECRET=your_binance_secret
COINBASE_API_KEY=your_coinbase_key
COINBASE_API_SECRET=your_coinbase_secret
KRAKEN_API_KEY=your_kraken_key
KRAKEN_API_SECRET=your_kraken_secret


Configuration Files

config/settings.py

Update the configuration file for your environment:

python

# Production settings
ENVIRONMENT = "production"
DEBUG = False

# Kafka production configuration
kafka: KafkaConfig = KafkaConfig(
    bootstrap_servers=["kafka1:9092", "kafka2:9092", "kafka3:9092"],
    security_protocol="SASL_SSL",
    sasl_mechanism="PLAIN",
    sasl_username="kafka_user",
    sasl_password="kafka_password"
)

# ML configuration for production
ml: MLConfig = MLConfig(
    inference_timeout=0.05,  # 50ms for high-performance environments
    confidence_threshold=0.9,  # Higher threshold for production
    model_update_interval=1800  # 30 minutes
)


Service Configuration

Apache Kafka

Production Kafka setup with proper partitioning and replication:

yaml

# docker-compose.override.yml (Production)
version: '3.8'
services:
  kafka:
    environment:
      KAFKA_NUM_PARTITIONS: 6
      KAFKA_DEFAULT_REPLICATION_FACTOR: 3
      KAFKA_LOG_RETENTION_HOURS: 168
      KAFKA_LOG_RETENTION_BYTES: 1073741824  # 1GB
      KAFKA_LOG_SEGMENT_BYTES: 268435456      # 256MB
      KAFKA_AUTO_CREATE_TOPICS_ENABLE: "false"


Apache Spark

Production Spark configuration:

python

# pipelines/spark_config.py
SPARK_CONFIG = {
    "spark.sql.adaptive.enabled": "true",
    "spark.sql.adaptive.coalescePartitions.enabled": "true",
    "spark.sql.adaptive.advisoryPartitionSizeInBytes": "128MB",
    "spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes": "256MB",
    "spark.serializer": "org.apache.spark.serializer.KryoSerializer",
    "spark.sql.execution.arrow.pyspark.enabled": "true",
    "spark.dynamicAllocation.enabled": "true",
    "spark.dynamicAllocation.minExecutors": "1",
    "spark.dynamicAllocation.maxExecutors": "10"
}


PostgreSQL

Production PostgreSQL configuration:

sql

-- postgresql.conf (Production)
shared_buffers = 4GB
effective_cache_size = 12GB
maintenance_work_mem = 1GB
checkpoint_completion_target = 0.9
wal_buffers = 16MB
default_statistics_target = 100
random_page_cost = 1.1
effective_io_concurrency = 200


Model Deployment

Training Models

    1.
    Prepare training data

    bash

python models/prepare_training_data.py --source historical_data.csv

2.
Train models

bash

python models/train_models.py --config config/training_config.yaml

3.
Deploy to production

bash

    python models/deploy_models.py --stage production


Model Versioning

Models are versioned using MLflow:


    Version format: {model_name}_{timestamp}

    Each model includes metadata:

        Training dataset size

        Hyperparameters

        Performance metrics

        Feature importance



Model Monitoring

Real-time model performance monitoring:


    Prediction accuracy tracking

    Data drift detection

    Concept drift alerts

    Automatic retraining triggers


Security Considerations

API Security


    Implement rate limiting

    Use API key authentication

    Enable HTTPS/TLS

    CORS configuration


Database Security


    Encrypted connections

    Regular backups

    Access control

    Audit logging


Network Security


    VPC configuration

    Security groups

    Network segmentation

    Firewall rules


Monitoring & Alerting

Key Metrics


    System Performance

        API response time (< 100ms)

        Throughput (requests/second)

        Error rate (< 1%)

        Memory/CPU usage


    Business Metrics

        Manipulation detection rate

        False positive rate

        Alert resolution time

        Model accuracy



Alerting Rules

yaml

# prometheus/alert_rules.yml
groups:
  - name: crypto_manipulation_alerts
    rules:
      - alert: HighResponseTime
        expr: histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m])) > 0.1
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "API response time is high"
          
      - alert: ManipulationDetectionFailure
        expr: rate(manipulation_detection_errors_total[5m]) > 0.01
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Manipulation detection is failing"


Grafana Dashboards

Pre-configured dashboards available at:


    System Overview: Real-time system health

    Detection Analytics: Manipulation detection metrics

    Model Performance: ML model accuracy and drift

    Exchange Monitoring: Individual exchange health


Scaling & Performance

Horizontal Scaling


    API Servers: Scale based on CPU/memory usage

    Spark Workers: Scale based on data processing load

    Kafka Consumers: Scale based on message throughput

    Database Read Replicas: Scale read operations


Performance Tuning


    Connection Pooling: Optimize database connections

    Caching: Redis for feature storage

    Batch Processing: Optimize batch sizes

    Memory Management: JVM tuning for Spark


Load Balancing

yaml

# nginx/nginx.conf
upstream api_servers {
    server api-server-1:8000;
    server api-server-2:8000;
    server api-server-3:8000;
}

server {
    listen 80;
    location / {
        proxy_pass http://api_servers;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}


Backup & Disaster Recovery

Database Backups

bash

# Daily backup script
#!/bin/bash
DATE=$(date +%Y%m%d_%H%M%S)
pg_dump -h postgres -U postgres crypto_manipulation > backup_$DATE.sql
aws s3 cp backup_$DATE.sql s3://crypto-manipulation-backups/


Model Backups


    MLflow model registry backup

    S3 storage for model artifacts

    Version control for model code


Disaster Recovery


    Multi-region deployment

    Database replication

    Automated failover

    Recovery procedures


Troubleshooting

Common Issues

High API Response Time

    1.Check system resources
    2.Review database query performance
    3.Optimize model inference
    4.Scale horizontally


Low Detection Accuracy

    1.Validate input data quality
    2.Check for model drift
    3.Retrain with new data
    4.Review feature engineering


Memory Issues

    1.Monitor Spark executors
    2.Optimize batch sizes
    3.Increase container memory
    4.Review garbage collection


Debug Commands

bash

# Check service health
docker-compose ps
kubectl get pods -n crypto-manipulation

# View logs
docker-compose logs -f api-server
kubectl logs -f deployment/api-server -n crypto-manipulation

# Check metrics
curl http://localhost:9090/api/v1/query?query=up
curl http://localhost:8000/metrics


Maintenance

Regular Tasks


    Daily: Check system health and alerts

    Weekly: Review model performance

    Monthly: Update dependencies and security patches

    Quarterly: Review and update detection thresholds


Model Updates

    1.Collect new training data
    2.Validate data quality
    3.Train new model versions
    4.A/B test performance
    5.Deploy to production
    6.Monitor performance


System Updates

    1.Test updates in staging
    2.Plan maintenance windows
    3.Implement blue-green deployment
    4.Monitor post-deployment metrics
    5.Rollback if issues detected


Support & Contact

For deployment support and technical assistance:


    Documentation: https://docs.crypto-manipulation-detector.com

    GitHub Issues: https://github.com/your-org/crypto-manipulation-detector/issues

    Email: support@your-company.com

    Slack: #crypto-manipulation-support


License & Compliance

Ensure compliance with:


    Data privacy regulations (GDPR, CCPA)

    Financial services regulations

    Exchange terms of service

    Data retention policies


Production Readiness Checklist


     All services deployed and running

     Monitoring and alerting configured

     Security hardening completed

     Backup and recovery tested

     Performance benchmarks met

     Documentation updated

     Team training completed

     Runbooks prepared

     Escalation procedures defined

     Compliance requirements met

