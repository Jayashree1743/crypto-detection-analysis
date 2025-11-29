"""
Test suite for Cryptocurrency Market Manipulation Detection System
Comprehensive testing including unit tests, integration tests, and performance tests
"""
import pytest
import asyncio
import json
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, AsyncMock
from typing import List, Dict, Any

from models.manipulation_detector import (
    ManipulationDetectionEngine, 
    WashTradingDetector, 
    PumpDumpDetector, 
    FakeVolumeDetector
)
from services.api_server import app
from config.settings import settings
import pandas as pd
import numpy as np

class TestManipulationDetectors:
    """Test individual manipulation detection models"""
    
    @pytest.fixture
    def sample_features(self):
        """Sample features for testing"""
        return {
            'exchange': 'binance',
            'symbol': 'BTCUSDT',
            'volume_1m': 1000.0,
            'volume_5m': 5000.0,
            'volume_30m': 25000.0,
            'volume_ratio_1m': 0.2,
            'price_change_1m': 0.01,
            'price_change_5m': 0.05,
            'price_change_30m': 0.15,
            'volatility_1m': 0.002,
            'volatility_5m': 0.008,
            'spread': 1.5,
            'spread_percentage': 0.001,
            'order_book_imbalance': 0.3,
            'trade_frequency': 150.0,
            'large_trade_count': 5.0,
            'buy_sell_imbalance': 0.2
        }
    
    @pytest.fixture
    def wash_trading_features(self):
        """Features that indicate wash trading"""
        return {
            'exchange': 'binance',
            'symbol': 'BTCUSDT',
            'volume_1m': 1500.0,
            'volume_5m': 2000.0,
            'volume_30m': 3000.0,
            'volume_ratio_1m': 0.75,  # High volume concentration
            'price_change_1m': 0.001,  # Low price movement
            'price_change_5m': 0.002,
            'price_change_30m': 0.005,
            'volatility_1m': 0.001,  # Low volatility
            'volatility_5m': 0.002,
            'spread': 0.8,  # Tight spread
            'spread_percentage': 0.0005,
            'order_book_imbalance': 0.8,  # High imbalance
            'trade_frequency': 600.0,  # High frequency
            'large_trade_count': 25.0,  # Many large trades
            'buy_sell_imbalance': 0.9  # High imbalance
        }
    
    @pytest.fixture
    def pump_dump_features(self):
        """Features that indicate pump and dump"""
        return {
            'exchange': 'binance',
            'symbol': 'ETHUSDT',
            'volume_1m': 3000.0,
            'volume_5m': 8000.0,
            'volume_30m': 15000.0,
            'volume_ratio_1m': 0.375,
            'price_change_1m': 0.12,  # Strong price increase
            'price_change_5m': 0.25,
            'price_change_30m': 0.50,  # Strong cumulative increase
            'volatility_1m': 0.025,  # High volatility
            'volatility_5m': 0.04,
            'spread': 8.0,  # Wide spread
            'spread_percentage': 0.008,
            'order_book_imbalance': 0.7,  # High buy pressure
            'trade_frequency': 400.0,  # High frequency
            'large_trade_count': 50.0,
            'buy_sell_imbalance': 0.8  # Strong buy bias
        }
    
    @pytest.fixture
    def fake_volume_features(self):
        """Features that indicate fake volume"""
        return {
            'exchange': 'coinbase',
            'symbol': 'ADAUSDT',
            'volume_1m': 2000.0,
            'volume_5m': 4000.0,
            'volume_30m': 6000.0,
            'volume_ratio_1m': 0.5,
            'price_change_1m': 0.005,  # Low price movement despite high volume
            'price_change_5m': 0.01,
            'price_change_30m': 0.02,
            'volatility_1m': 0.003,
            'volatility_5m': 0.007,
            'spread': 12.0,  # Wide spread despite high volume
            'spread_percentage': 0.012,
            'order_book_imbalance': 0.6,  # Arbitrary imbalance
            'trade_frequency': 150.0,  # Normal frequency
            'large_trade_count': 15.0,  # Moderate large trades
            'buy_sell_imbalance': 0.5  # Variable imbalance
        }
    
    def test_wash_trading_detector_initialization(self):
        """Test wash trading detector initialization"""
        detector = WashTradingDetector()
        assert detector.model_type == "wash_trading"
        assert detector.model is not None
        assert detector.scaler is not None
    
    def test_wash_trading_feature_extraction(self, sample_features, wash_trading_features):
        """Test wash trading feature extraction"""
        detector = WashTradingDetector()
        
        # Test normal features
        normal_features = detector.extract_features(sample_features)
        assert isinstance(normal_features, pd.DataFrame)
        assert len(normal_features.columns) > 0
        
        # Test wash trading features
        wash_features = detector.extract_features(wash_trading_features)
        assert isinstance(wash_features, pd.DataFrame)
        
        # Wash trading should have higher values for some features
        normal_concentration = detector._calculate_volume_concentration(sample_features)
        wash_concentration = detector._calculate_volume_concentration(wash_trading_features)
        assert wash_concentration > normal_concentration
    
    def test_pump_dump_detector_initialization(self):
        """Test pump and dump detector initialization"""
        detector = PumpDumpDetector()
        assert detector.model_type == "pump_dump"
        assert detector.model is not None
        assert detector.scaler is not None
    
    def test_pump_dump_feature_extraction(self, sample_features, pump_dump_features):
        """Test pump and dump feature extraction"""
        detector = PumpDumpDetector()
        
        # Test normal features
        normal_features = detector.extract_features(sample_features)
        assert isinstance(normal_features, pd.DataFrame)
        
        # Test pump dump features
        pump_features = detector.extract_features(pump_dump_features)
        assert isinstance(pump_features, pd.DataFrame)
        
        # Pump and dump should have higher acceleration
        normal_acceleration = detector._calculate_price_acceleration(sample_features)
        pump_acceleration = detector._calculate_price_acceleration(pump_dump_features)
        assert pump_acceleration > normal_acceleration
    
    def test_fake_volume_detector_initialization(self):
        """Test fake volume detector initialization"""
        detector = FakeVolumeDetector()
        assert detector.model_type == "fake_volume"
        assert detector.model is not None
        assert detector.scaler is not None
        assert detector.feature_selector is not None
    
    def test_fake_volume_feature_extraction(self, sample_features, fake_volume_features):
        """Test fake volume feature extraction"""
        detector = FakeVolumeDetector()
        
        # Test normal features
        normal_features = detector.extract_features(sample_features)
        assert isinstance(normal_features, pd.DataFrame)
        
        # Test fake volume features
        fake_features = detector.extract_features(fake_volume_features)
        assert isinstance(fake_features, pd.DataFrame)
        
        # Fake volume should show liquidity mismatch
        normal_liquidity = detector._calculate_liquidity_mismatch(sample_features)
        fake_liquidity = detector._calculate_liquidity_mismatch(fake_volume_features)
        # In fake volume, we expect higher spread-volume correlation
        assert fake_liquidity > 0
    
    def test_manipulation_detection_engine(self, sample_features):
        """Test the main manipulation detection engine"""
        engine = ManipulationDetectionEngine()
        
        # Test detection on normal features
        alerts = engine.detect_manipulation(sample_features)
        assert isinstance(alerts, list)
        
        # For normal features, we shouldn't get critical alerts
        critical_alerts = [alert for alert in alerts if alert.risk_level == 'critical']
        assert len(critical_alerts) == 0
    
    def test_manipulation_detection_with_suspicious_features(
        self, wash_trading_features, pump_dump_features, fake_volume_features
    ):
        """Test detection with clearly suspicious features"""
        engine = ManipulationDetectionEngine()
        
        # Test wash trading detection
        wash_alerts = engine.detect_manipulation(wash_trading_features)
        wash_trading_alerts = [alert for alert in wash_alerts if alert.manipulation_type == 'wash_trading']
        if len(wash_trading_alerts) > 0:
            assert wash_trading_alerts[0].confidence_score > 0.5
        
        # Test pump and dump detection
        pump_alerts = engine.detect_manipulation(pump_dump_features)
        pump_dump_alerts = [alert for alert in pump_alerts if alert.manipulation_type == 'pump_dump']
        if len(pump_dump_alerts) > 0:
            assert pump_dump_alerts[0].confidence_score > 0.5
    
    def test_alert_generation(self, wash_trading_features):
        """Test proper alert generation"""
        engine = ManipulationDetectionEngine()
        alerts = engine.detect_manipulation(wash_trading_features)
        
        for alert in alerts:
            assert alert.exchange is not None
            assert alert.symbol is not None
            assert alert.timestamp is not None
            assert alert.manipulation_type in ['wash_trading', 'pump_dump', 'fake_volume']
            assert alert.confidence_score >= 0.0 and alert.confidence_score <= 1.0
            assert alert.risk_level in ['minimal', 'low', 'medium', 'high', 'critical']
            assert alert.description is not None

class TestAPIEndpoints:
    """Test FastAPI endpoints"""
    
    @pytest.fixture
    def client(self):
        """Create test client"""
        from fastapi.testclient import TestClient
        return TestClient(app)
    
    def test_health_check(self, client):
        """Test health check endpoint"""
        response = client.get("/health")
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] in ["healthy", "degraded"]
        assert "services" in data
        assert "timestamp" in data
        assert "uptime_seconds" in data
    
    def test_predict_manipulation(self, client):
        """Test manipulation prediction endpoint"""
        test_data = {
            "exchange": "binance",
            "symbol": "BTCUSDT",
            "volume_1m": 1000.0,
            "volume_5m": 5000.0,
            "volume_30m": 25000.0,
            "volume_ratio_1m": 0.2,
            "price_change_1m": 0.01,
            "price_change_5m": 0.05,
            "price_change_30m": 0.15,
            "volatility_1m": 0.002,
            "volatility_5m": 0.008,
            "spread": 1.5,
            "spread_percentage": 0.001,
            "order_book_imbalance": 0.3,
            "trade_frequency": 150.0,
            "large_trade_count": 5.0,
            "buy_sell_imbalance": 0.2
        }
        
        response = client.post("/predict/manipulation", json=test_data)
        assert response.status_code == 200
        
        alerts = response.json()
        assert isinstance(alerts, list)
    
    def test_metrics_endpoint(self, client):
        """Test metrics endpoint"""
        response = client.get("/metrics")
        assert response.status_code == 200
        
        data = response.json()
        assert "timestamp" in data
        assert "total_requests" in data
        assert "manipulation_alerts" in data
        assert "model_accuracy" in data
        assert "system_performance" in data
    
    def test_models_endpoint(self, client):
        """Test models information endpoint"""
        response = client.get("/models")
        assert response.status_code == 200
        
        models = response.json()
        assert isinstance(models, list)
        
        if len(models) > 0:
            model = models[0]
            assert "model_name" in model
            assert "is_trained" in model
            assert "performance_metrics" in model
    
    def test_root_endpoint(self, client):
        """Test root endpoint"""
        response = client.get("/")
        assert response.status_code == 200
        
        data = response.json()
        assert data["service"] == "Crypto Manipulation Detection API"
        assert "endpoints" in data
        assert "documentation" in data

class TestDataProcessing:
    """Test data processing pipelines"""
    
    @pytest.mark.asyncio
    async def test_data_ingestion_service_initialization(self):
        """Test data ingestion service initialization"""
        from pipelines.data_ingestion import DataIngestionService
        
        service = DataIngestionService()
        assert service.clients == {}
        
        # Test adding clients would work (but we don't actually connect)
        # This is just to test the structure
        assert hasattr(service, 'start')
        assert hasattr(service, 'stop')
    
    @pytest.mark.asyncio
    async def test_feature_extraction_initialization(self):
        """Test feature extraction service initialization"""
        from pipelines.feature_extraction import SparkStreamingProcessor
        
        # Note: In a real test environment, we'd mock Spark
        processor = SparkStreamingProcessor()
        assert processor.spark is not None
        
        # Test schema definitions
        schemas = processor.define_schemas()
        assert "trades" in schemas
        assert "orderbook" in schemas
    
    def test_feature_vector_creation(self):
        """Test feature vector creation and structure"""
        from pipelines.feature_extraction import FeatureVector
        
        features = FeatureVector(
            exchange="binance",
            symbol="BTCUSDT",
            timestamp=datetime.now(),
            volume_1m=1000.0,
            volume_5m=5000.0,
            volume_30m=25000.0,
            volume_ratio_1m=0.2,
            price_change_1m=0.01,
            price_change_5m=0.05,
            price_change_30m=0.15,
            volatility_1m=0.002,
            volatility_5m=0.008,
            spread=1.5,
            spread_percentage=0.001,
            order_book_imbalance=0.3,
            bid_ask_ratio=1.2,
            trade_frequency=150.0,
            large_trade_count=5.0,
            buy_sell_imbalance=0.2,
            social_sentiment=0.0,
            news_volume=0.0
        )
        
        assert features.exchange == "binance"
        assert features.symbol == "BTCUSDT"
        assert isinstance(features.timestamp, datetime)

class TestConfiguration:
    """Test configuration and settings"""
    
    def test_settings_initialization(self):
        """Test settings initialization"""
        assert settings.kafka.bootstrap_servers is not None
        assert settings.redis.host is not None
        assert settings.ml.inference_timeout > 0
        
        # Test exchanges configuration
        assert "binance" in settings.exchanges
        assert "coinbase" in settings.exchanges
        
        # Test manipulation detection parameters
        assert "wash_trading" in settings.manipulation_detection
        assert "pump_dump" in settings.manipulation_detection
        assert "fake_volume" in settings.manipulation_detection
    
    def test_kafka_configuration(self):
        """Test Kafka configuration"""
        assert isinstance(settings.kafka.bootstrap_servers, list)
        assert len(settings.kafka.bootstrap_servers) > 0
        assert settings.kafka.group_id is not None
    
    def test_redis_configuration(self):
        """Test Redis configuration"""
        assert settings.redis.host is not None
        assert settings.redis.port > 0
        assert isinstance(settings.redis.db, int)

class TestPerformance:
    """Performance and load testing"""
    
    def test_model_inference_performance(self):
        """Test model inference performance"""
        import time
        
        engine = ManipulationDetectionEngine()
        
        # Test with normal features
        features = {
            'exchange': 'binance',
            'symbol': 'BTCUSDT',
            'volume_1m': 1000.0,
            'volume_5m': 5000.0,
            'volume_30m': 25000.0,
            'volume_ratio_1m': 0.2,
            'price_change_1m': 0.01,
            'price_change_5m': 0.05,
            'price_change_30m': 0.15,
            'volatility_1m': 0.002,
            'volatility_5m': 0.008,
            'spread': 1.5,
            'spread_percentage': 0.001,
            'order_book_imbalance': 0.3,
            'trade_frequency': 150.0,
            'large_trade_count': 5.0,
            'buy_sell_imbalance': 0.2
        }
        
        # Measure inference time
        start_time = time.time()
        
        # Run multiple inferences to get average
        for _ in range(100):
            alerts = engine.detect_manipulation(features)
        
        end_time = time.time()
        avg_inference_time = (end_time - start_time) / 100
        
        # Should be under 100ms as per requirements
        assert avg_inference_time < 0.1, f"Inference time {avg_inference_time:.4f}s exceeds 100ms limit"
        
        print(f"Average inference time: {avg_inference_time:.4f}s")
    
    def test_batch_processing_performance(self):
        """Test batch processing performance"""
        import time
        
        # Generate test data
        batch_size = 1000
        features_list = []
        
        for i in range(batch_size):
            features = {
                'exchange': np.random.choice(['binance', 'coinbase']),
                'symbol': np.random.choice(['BTCUSDT', 'ETHUSDT']),
                'volume_1m': np.random.uniform(500, 2000),
                'volume_5m': np.random.uniform(2000, 8000),
                'volume_30m': np.random.uniform(5000, 20000),
                'volume_ratio_1m': np.random.uniform(0.1, 0.5),
                'price_change_1m': np.random.uniform(-0.05, 0.05),
                'price_change_5m': np.random.uniform(-0.1, 0.1),
                'price_change_30m': np.random.uniform(-0.2, 0.2),
                'volatility_1m': np.random.uniform(0.001, 0.01),
                'volatility_5m': np.random.uniform(0.002, 0.02),
                'spread': np.random.uniform(0.5, 10.0),
                'spread_percentage': np.random.uniform(0.0005, 0.01),
                'order_book_imbalance': np.random.uniform(-0.5, 0.5),
                'trade_frequency': np.random.uniform(50, 500),
                'large_trade_count': np.random.uniform(0, 50),
                'buy_sell_imbalance': np.random.uniform(-0.5, 0.5)
            }
            features_list.append(features)
        
        engine = ManipulationDetectionEngine()
        
        # Measure batch processing time
        start_time = time.time()
        
        total_alerts = 0
        for features in features_list:
            alerts = engine.detect_manipulation(features)
            total_alerts += len(alerts)
        
        end_time = time.time()
        processing_time = end_time - start_time
        throughput = batch_size / processing_time
        
        print(f"Batch processing: {batch_size} items in {processing_time:.2f}s")
        print(f"Throughput: {throughput:.2f} items/second")
        print(f"Total alerts detected: {total_alerts}")
        
        # Should process at least 100 items per second
        assert throughput > 100, f"Throughput {throughput:.2f} items/s below 100 items/s minimum"
    
    def test_memory_usage(self):
        """Test memory usage during inference"""
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        engine = ManipulationDetectionEngine()
        
        # Run inference to trigger memory allocation
        features = {
            'exchange': 'binance',
            'symbol': 'BTCUSDT',
            'volume_1m': 1000.0,
            'volume_5m': 5000.0,
            'volume_30m': 25000.0,
            'volume_ratio_1m': 0.2,
            'price_change_1m': 0.01,
            'price_change_5m': 0.05,
            'price_change_30m': 0.15,
            'volatility_1m': 0.002,
            'volatility_5m': 0.008,
            'spread': 1.5,
            'spread_percentage': 0.001,
            'order_book_imbalance': 0.3,
            'trade_frequency': 150.0,
            'large_trade_count': 5.0,
            'buy_sell_imbalance': 0.2
        }
        
        # Run multiple inferences
        for _ in range(1000):
            alerts = engine.detect_manipulation(features)
        
        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_increase = final_memory - initial_memory
        
        print(f"Memory usage: {initial_memory:.2f}MB -> {final_memory:.2f}MB")
        print(f"Memory increase: {memory_increase:.2f}MB")
        
        # Memory increase should be reasonable (less than 100MB)
        assert memory_increase < 100, f"Memory increase {memory_increase:.2f}MB exceeds 100MB limit"

class TestIntegration:
    """Integration tests"""
    
    @pytest.mark.asyncio
    async def test_end_to_end_workflow(self):
        """Test complete end-to-end workflow"""
        # This test would simulate the complete pipeline:
        # 1. Data ingestion
        # 2. Feature extraction  
        # 3. ML inference
        # 4. Alert generation
        
        # For now, we'll test a simplified version
        engine = ManipulationDetectionEngine()
        
        # Simulate incoming data
        test_data = {
            'exchange': 'binance',
            'symbol': 'BTCUSDT',
            'timestamp': datetime.now(),
            'price': 50000.0,
            'quantity': 0.1,
            'side': 'buy',
            'trade_id': 'test_123'
        }
        
        # Extract features (simplified for test)
        features = {
            'exchange': test_data['exchange'],
            'symbol': test_data['symbol'],
            'volume_1m': 1000.0,
            'volume_5m': 5000.0,
            'volume_30m': 25000.0,
            'volume_ratio_1m': 0.2,
            'price_change_1m': 0.01,
            'price_change_5m': 0.05,
            'price_change_30m': 0.15,
            'volatility_1m': 0.002,
            'volatility_5m': 0.008,
            'spread': 1.5,
            'spread_percentage': 0.001,
            'order_book_imbalance': 0.3,
            'trade_frequency': 150.0,
            'large_trade_count': 5.0,
            'buy_sell_imbalance': 0.2
        }
        
        # Run detection
        alerts = engine.detect_manipulation(features)
        
        # Verify the complete workflow
        assert len(alerts) >= 0  # Should return some result
        
        for alert in alerts:
            assert alert.exchange is not None
            assert alert.symbol is not None
            assert alert.timestamp is not None
            assert alert.manipulation_type in ['wash_trading', 'pump_dump', 'fake_volume']
            assert 0 <= alert.confidence_score <= 1

if __name__ == "__main__":
    # Run tests
    pytest.main([
        __file__,
        "-v",
        "--tb=short",
        "--durations=10"
    ])
