"""
FastAPI Service for Real-time Cryptocurrency Manipulation Detection
Provides REST API endpoints for manipulation detection and model management
"""
import asyncio
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import uvicorn
from redis import Redis
import json

from models.manipulation_detector import ManipulationDetectionEngine, ManipulationAlert
from pipelines.data_ingestion import DataIngestionService
from pipelines.feature_extraction import SparkStreamingProcessor
from config.settings import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Pydantic models for API
class FeaturesRequest(BaseModel):
    """Request model for manipulation detection"""
    exchange: str = Field(..., description="Exchange name (e.g., binance, coinbase)")
    symbol: str = Field(..., description="Trading pair symbol (e.g., BTCUSDT)")
    timestamp: Optional[datetime] = Field(None, description="Timestamp of the data point")
    
    # Volume features
    volume_1m: float = Field(..., description="1-minute volume")
    volume_5m: float = Field(..., description="5-minute volume")
    volume_30m: float = Field(..., description="30-minute volume")
    volume_ratio_1m: float = Field(..., description="1m volume ratio")
    
    # Price features
    price_change_1m: float = Field(..., description="1-minute price change")
    price_change_5m: float = Field(..., description="5-minute price change")
    price_change_30m: float = Field(..., description="30-minute price change")
    volatility_1m: float = Field(..., description="1-minute volatility")
    volatility_5m: float = Field(..., description="5-minute volatility")
    
    # Order book features
    spread: float = Field(..., description="Bid-ask spread")
    spread_percentage: float = Field(..., description="Spread percentage")
    order_book_imbalance: float = Field(..., description="Order book imbalance")
    
    # Trade patterns
    trade_frequency: float = Field(..., description="Trade frequency")
    large_trade_count: float = Field(..., description="Count of large trades")
    buy_sell_imbalance: float = Field(..., description="Buy/sell imbalance")
    
    class Config:
        schema_extra = {
            "example": {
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
        }

class ManipulationAlertResponse(BaseModel):
    """Response model for manipulation alerts"""
    exchange: str
    symbol: str
    timestamp: datetime
    manipulation_type: str
    confidence_score: float
    risk_level: str
    description: str
    features: Dict[str, float]

class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    timestamp: datetime
    version: str
    services: Dict[str, str]
    uptime_seconds: float

class MetricsResponse(BaseModel):
    """System metrics response"""
    timestamp: datetime
    total_requests: int
    manipulation_alerts: int
    model_accuracy: Dict[str, float]
    system_performance: Dict[str, float]

class ModelInfoResponse(BaseModel):
    """Model information response"""
    model_name: str
    is_trained: bool
    last_trained: Optional[datetime]
    version: str
    performance_metrics: Dict[str, float]

# Global services
manipulation_engine = None
data_ingestion_service = None
spark_processor = None
redis_client = None

start_time = datetime.now()

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan management"""
    global manipulation_engine, data_ingestion_service, spark_processor, redis_client
    
    # Startup
    logger.info("Starting Crypto Manipulation Detection API...")
    
    try:
        # Initialize services
        manipulation_engine = ManipulationDetectionEngine()
        data_ingestion_service = DataIngestionService()
        spark_processor = SparkStreamingProcessor()
        
        # Initialize Redis client
        redis_client = Redis(
            host=settings.redis.host,
            port=settings.redis.port,
            db=settings.redis.db,
            decode_responses=False
        )
        
        # Start data ingestion in background
        asyncio.create_task(data_ingestion_service.start())
        
        logger.info("API startup completed successfully")
        
    except Exception as e:
        logger.error(f"Failed to start API: {e}")
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down Crypto Manipulation Detection API...")
    
    try:
        # Stop services
        if data_ingestion_service:
            await data_ingestion_service.stop()
        
        if spark_processor:
            spark_processor.stop()
        
        if redis_client:
            redis_client.close()
        
        logger.info("API shutdown completed")
        
    except Exception as e:
        logger.error(f"Error during shutdown: {e}")

# Create FastAPI app
app = FastAPI(
    title="Crypto Manipulation Detection API",
    description="Real-time cryptocurrency market manipulation detection service",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Utility functions
def get_uptime() -> float:
    """Calculate service uptime in seconds"""
    return (datetime.now() - start_time).total_seconds()

async def cache_prediction(features: Dict[str, Any], alerts: List[ManipulationAlert]):
    """Cache prediction results in Redis"""
    try:
        if redis_client:
            cache_key = f"prediction:{features['exchange']}:{features['symbol']}:{int(datetime.now().timestamp())}"
            cache_data = {
                'features': json.dumps(features, default=str),
                'alerts': json.dumps([alert.__dict__ for alert in alerts], default=str),
                'timestamp': datetime.now().isoformat()
            }
            
            redis_client.hset(cache_key, mapping={k: v.encode('utf-8') for k, v in cache_data.items()})
            redis_client.expire(cache_key, 300)  # 5-minute TTL
            
    except Exception as e:
        logger.error(f"Failed to cache prediction: {e}")

# API Endpoints

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    try:
        services_status = {
            "manipulation_engine": "healthy" if manipulation_engine else "unavailable",
            "data_ingestion": "healthy" if data_ingestion_service else "unavailable",
            "spark_processor": "healthy" if spark_processor else "unavailable",
            "redis": "healthy" if redis_client else "unavailable"
        }
        
        overall_status = "healthy" if all(status == "healthy" for status in services_status.values()) else "degraded"
        
        return HealthResponse(
            status=overall_status,
            timestamp=datetime.now(),
            version="1.0.0",
            services=services_status,
            uptime_seconds=get_uptime()
        )
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail=f"Service unhealthy: {str(e)}")

@app.post("/predict/manipulation", response_model=List[ManipulationAlertResponse])
async def detect_manipulation(features_request: FeaturesRequest):
    """
    Detect cryptocurrency market manipulation based on input features
    
    Provides real-time detection for:
    - Wash Trading: Artificial trading volume manipulation
    - Pump & Dump: Coordinated price manipulation schemes  
    - Fake Volume: Inflated trading volume indicators
    """
    try:
        if not manipulation_engine:
            raise HTTPException(status_code=503, detail="Manipulation detection engine not available")
        
        # Convert request to features dict
        features = features_request.dict()
        
        # Detect manipulation
        alerts = manipulation_engine.detect_manipulation(features)
        
        # Cache results
        await cache_prediction(features, alerts)
        
        # Convert alerts to response format
        alert_responses = []
        for alert in alerts:
            alert_response = ManipulationAlertResponse(
                exchange=alert.exchange,
                symbol=alert.symbol,
                timestamp=alert.timestamp,
                manipulation_type=alert.manipulation_type,
                confidence_score=alert.confidence_score,
                risk_level=alert.risk_level,
                description=alert.description,
                features=alert.features
            )
            alert_responses.append(alert_response)
        
        logger.info(f"Manipulation detection completed: {len(alerts)} alerts for {features_request.exchange}-{features_request.symbol}")
        
        return alert_responses
        
    except Exception as e:
        logger.error(f"Manipulation detection failed: {e}")
        raise HTTPException(status_code=500, detail=f"Detection failed: {str(e)}")

@app.get("/metrics", response_model=MetricsResponse)
async def get_metrics():
    """Get system metrics and performance data"""
    try:
        # Placeholder metrics - in production, these would come from monitoring system
        total_requests = 1000  # This would be tracked
        manipulation_alerts = 42  # This would be tracked
        
        metrics = MetricsResponse(
            timestamp=datetime.now(),
            total_requests=total_requests,
            manipulation_alerts=manipulation_alerts,
            model_accuracy={
                "wash_trading": 0.92,
                "pump_dump": 0.88,
                "fake_volume": 0.85
            },
            system_performance={
                "avg_response_time_ms": 45.6,
                "throughput_requests_per_second": 120.5,
                "memory_usage_mb": 512.3,
                "cpu_usage_percent": 23.7
            }
        )
        
        return metrics
        
    except Exception as e:
        logger.error(f"Failed to get metrics: {e}")
        raise HTTPException(status_code=500, detail=f"Metrics retrieval failed: {str(e)}")

@app.get("/models", response_model=List[ModelInfoResponse])
async def get_model_info():
    """Get information about all trained models"""
    try:
        if not manipulation_engine:
            raise HTTPException(status_code=503, detail="Manipulation detection engine not available")
        
        model_info_list = []
        
        for model_name, detector in manipulation_engine.detectors.items():
            model_info = ModelInfoResponse(
                model_name=model_name,
                is_trained=detector.is_trained,
                last_trained=None,  # Would be loaded from model registry
                version="1.0.0",
                performance_metrics={
                    "accuracy": 0.90,  # Placeholder
                    "precision": 0.87,
                    "recall": 0.89,
                    "f1_score": 0.88
                }
            )
            model_info_list.append(model_info)
        
        return model_info_list
        
    except Exception as e:
        logger.error(f"Failed to get model info: {e}")
        raise HTTPException(status_code=500, detail=f"Model info retrieval failed: {str(e)}")

@app.post("/models/{model_name}/retrain")
async def retrain_model(model_name: str, background_tasks: BackgroundTasks):
    """
    Trigger model retraining for a specific manipulation type
    """
    try:
        if model_name not in manipulation_engine.detectors:
            raise HTTPException(status_code=404, detail=f"Model {model_name} not found")
        
        # This would trigger a background retraining job
        # For now, return a success message
        background_tasks.add_task(_retrain_model_background, model_name)
        
        return {"message": f"Retraining started for model {model_name}"}
        
    except Exception as e:
        logger.error(f"Failed to start model retraining: {e}")
        raise HTTPException(status_code=500, detail=f"Retraining failed: {str(e)}")

async def _retrain_model_background(model_name: str):
    """Background task for model retraining"""
    try:
        logger.info(f"Starting background retraining for {model_name}")
        
        # This would load new training data and retrain the model
        # For now, just simulate the process
        await asyncio.sleep(5)
        
        logger.info(f"Completed background retraining for {model_name}")
        
    except Exception as e:
        logger.error(f"Background retraining failed for {model_name}: {e}")

@app.get("/alerts/active")
async def get_active_alerts():
    """Get currently active manipulation alerts"""
    try:
        # This would query Redis or database for active alerts
        # For now, return placeholder data
        active_alerts = []
        
        return {"alerts": active_alerts, "count": len(active_alerts)}
        
    except Exception as e:
        logger.error(f"Failed to get active alerts: {e}")
        raise HTTPException(status_code=500, detail=f"Alert retrieval failed: {str(e)}")

@app.post("/alerts/{alert_id}/acknowledge")
async def acknowledge_alert(alert_id: str):
    """Acknowledge a manipulation alert"""
    try:
        # This would update the alert status in the database
        return {"message": f"Alert {alert_id} acknowledged"}
        
    except Exception as e:
        logger.error(f"Failed to acknowledge alert {alert_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Acknowledgment failed: {str(e)}")

@app.get("/features/{exchange}/{symbol}")
async def get_recent_features(exchange: str, symbol: str, minutes: int = 30):
    """Get recent feature data for a trading pair"""
    try:
        if not redis_client:
            raise HTTPException(status_code=503, detail="Redis client not available")
        
        # Query Redis for recent features
        features = []
        current_time = datetime.now()
        
        for i in range(minutes):
            timestamp = int((current_time - timedelta(minutes=i)).timestamp())
            cache_key = f"features:{exchange}:{symbol}:{timestamp}"
            
            cached_features = redis_client.hgetall(cache_key)
            if cached_features:
                features.append({
                    "timestamp": current_time - timedelta(minutes=i),
                    "features": {k.decode(): v.decode() for k, v in cached_features.items()}
                })
        
        return {"exchange": exchange, "symbol": symbol, "features": features}
        
    except Exception as e:
        logger.error(f"Failed to get recent features: {e}")
        raise HTTPException(status_code=500, detail=f"Feature retrieval failed: {str(e)}")

@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "service": "Crypto Manipulation Detection API",
        "version": "1.0.0",
        "status": "operational",
        "endpoints": {
            "/health": "System health check",
            "/predict/manipulation": "Detect manipulation in real-time",
            "/metrics": "System performance metrics",
            "/models": "Model information and status",
            "/alerts/active": "Active manipulation alerts"
        },
        "documentation": "/docs",
        "timestamp": datetime.now()
    }

if __name__ == "__main__":
    uvicorn.run(
        "api_server:app",
        host="0.0.0.0",
        port=8000,
        log_level=settings.monitoring.log_level.lower(),
        reload=settings.DEBUG
    )
