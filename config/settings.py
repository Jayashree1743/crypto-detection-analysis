"""
Configuration settings for the Crypto Manipulation Detection System
"""
import os
from dataclasses import dataclass
from typing import List, Dict, Any

@dataclass
class KafkaConfig:
    """Kafka configuration settings"""
    bootstrap_servers: List[str]
    security_protocol: str = "PLAINTEXT"
    sasl_mechanism: str = "PLAIN"
    sasl_username: str = ""
    sasl_password: str = ""
    group_id: str = "crypto-manipulation-detector"
    auto_offset_reset: str = "latest"
    enable_auto_commit: bool = True

@dataclass
class RedisConfig:
    """Redis configuration settings"""
    host: str = "localhost"
    port: int = 6379
    db: int = 0
    password: str = ""
    decode_responses: bool = True
    socket_timeout: float = 1.0

@dataclass
class DatabaseConfig:
    """Database configuration settings"""
    host: str = "localhost"
    port: int = 5432
    database: str = "crypto_manipulation"
    username: str = "postgres"
    password: str = "postgres"
    pool_size: int = 10
    max_overflow: int = 20

@dataclass
class MLConfig:
    """Machine Learning configuration settings"""
    model_registry_path: str = "models"
    experiment_tracking_uri: str = "http://mlflow:5000"
    inference_timeout: float = 0.1  # 100ms for real-time detection
    feature_store_ttl: int = 300    # 5 minutes
    model_update_interval: int = 3600  # 1 hour
    confidence_threshold: float = 0.8
    drift_threshold: float = 0.15

@dataclass
class MonitoringConfig:
    """Monitoring configuration settings"""
    grafana_url: str = "http://grafana:3000"
    cloudwatch_namespace: str = "CryptoManipulationDetector"
    alert_webhook_url: str = ""
    log_level: str = "INFO"
    metrics_retention_days: int = 30

@dataclass
class WebSocketConfig:
    """WebSocket configuration settings for exchange connections"""
    connection_timeout: float = 10.0
    reconnect_attempts: int = 5
    reconnect_delay: float = 1.0
    ping_interval: float = 20.0
    max_message_size: int = 1024 * 1024  # 1MB

class Settings:
    """Main application settings"""
    
    # Environment
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")
    DEBUG: bool = os.getenv("DEBUG", "true").lower() == "true"
    
    # Kafka
    kafka: KafkaConfig = KafkaConfig(
        bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092").split(",")
    )
    
    # Redis
    redis: RedisConfig = RedisConfig(
        host=os.getenv("REDIS_HOST", "redis"),
        port=int(os.getenv("REDIS_PORT", "6379"))
    )
    
    # Database
    database: DatabaseConfig = DatabaseConfig(
        host=os.getenv("DATABASE_HOST", "postgres"),
        port=int(os.getenv("DATABASE_PORT", "5432"))
    )
    
    # Machine Learning
    ml: MLConfig = MLConfig(
        experiment_tracking_uri=os.getenv("MLFLOW_TRACKING_URI", "http://mlflow:5000"),
        model_registry_path=os.getenv("MODEL_REGISTRY_PATH", "/app/models")
    )
    
    # Monitoring
    monitoring: MonitoringConfig = MonitoringConfig(
        grafana_url=os.getenv("GRAFANA_URL", "http://grafana:3000"),
        log_level=os.getenv("LOG_LEVEL", "INFO")
    )
    
    # WebSocket
    websocket: WebSocketConfig = WebSocketConfig(
        connection_timeout=float(os.getenv("WEBSOCKET_TIMEOUT", "10.0")),
        reconnect_attempts=int(os.getenv("WEBSOCKET_RECONNECT_ATTEMPTS", "5"))
    )
    
    # Exchanges Configuration
    exchanges: Dict[str, Dict[str, Any]] = {
        "binance": {
            "websocket_url": "wss://stream.binance.com:9443/ws",
            "rest_api_url": "https://api.binance.com/api/v3",
            "symbols": ["btcusdt", "ethusdt", "adausdt"],
            "rate_limit": 1200
        },
        "coinbase": {
            "websocket_url": "wss://ws-feed.exchange.coinbase.com",
            "rest_api_url": "https://api.exchange.coinbase.com",
            "symbols": ["BTC-USD", "ETH-USD", "ADA-USD"],
            "rate_limit": 100
        },
        "kraken": {
            "websocket_url": "wss://ws.kraken.com",
            "rest_api_url": "https://api.kraken.com/0/public",
            "symbols": ["XBT/USD", "ETH/USD", "ADA/USD"],
            "rate_limit": 1
        }
    }
    
    # Manipulation Detection Parameters
    manipulation_detection: Dict[str, Dict[str, Any]] = {
        "wash_trading": {
            "min_trades_threshold": 100,
            "time_window_minutes": 5,
            "volume_deviation_threshold": 3.0,
            "price_deviation_threshold": 0.01,
            "account_correlation_threshold": 0.8
        },
        "pump_dump": {
            "min_volume_multiplier": 2.0,
            "price_increase_threshold": 0.1,  # 10%
            "dump_price_threshold": -0.05,    # 5% drop
            "time_window_minutes": 30,
            "organizer_accounts": 5
        },
        "fake_volume": {
            "volume_deviation_threshold": 2.5,
            "liquidity_threshold": 0.3,
            "spread_analysis_window": 100,
            "volume_profile_threshold": 0.7
        }
    }

# Global settings instance
settings = Settings()
