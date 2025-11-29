"""
Model Training Pipeline
Trains all manipulation detection models using historical data
"""
import logging
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import json
from typing import List, Dict, Any
from pathlib import Path

from models.manipulation_detector import ManipulationDetectionEngine
from config.settings import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def generate_synthetic_training_data(num_samples: int = 10000) -> tuple[List[Dict[str, Any]], Dict[str, List[int]]]:
    """
    Generate synthetic training data for demonstration
    In production, this would load real historical data
    """
    
    logger.info(f"Generating {num_samples} synthetic training samples...")
    
    features_list = []
    labels = {
        'wash_trading': [],
        'pump_dump': [],
        'fake_volume': []
    }
    
    # Generate normal trading data
    normal_samples = int(num_samples * 0.7)
    for i in range(normal_samples):
        features = {
            'exchange': np.random.choice(['binance', 'coinbase', 'kraken']),
            'symbol': np.random.choice(['BTCUSDT', 'ETHUSDT', 'ADAUSDT']),
            'volume_1m': np.random.lognormal(6, 1),  # Log-normal distribution for volume
            'volume_5m': np.random.lognormal(8, 1),
            'volume_30m': np.random.lognormal(10, 1),
            'volume_ratio_1m': np.random.uniform(0.1, 0.5),
            'price_change_1m': np.random.normal(0, 0.002),
            'price_change_5m': np.random.normal(0, 0.01),
            'price_change_30m': np.random.normal(0, 0.03),
            'volatility_1m': np.random.uniform(0.001, 0.005),
            'volatility_5m': np.random.uniform(0.002, 0.01),
            'spread': np.random.uniform(0.5, 5.0),
            'spread_percentage': np.random.uniform(0.0005, 0.005),
            'order_book_imbalance': np.random.uniform(-0.3, 0.3),
            'trade_frequency': np.random.uniform(50, 200),
            'large_trade_count': np.random.uniform(0, 10),
            'buy_sell_imbalance': np.random.uniform(-0.2, 0.2)
        }
        
        features_list.append(features)
        
        # Normal samples (no manipulation)
        labels['wash_trading'].append(0)
        labels['pump_dump'].append(0)
        labels['fake_volume'].append(0)
    
    # Generate wash trading data
    wash_trading_samples = int(num_samples * 0.1)
    for i in range(wash_trading_samples):
        features = {
            'exchange': np.random.choice(['binance', 'coinbase']),
            'symbol': np.random.choice(['BTCUSDT', 'ETHUSDT']),
            'volume_1m': np.random.uniform(500, 2000),  # High volume concentration
            'volume_5m': np.random.uniform(1000, 3000),
            'volume_30m': np.random.uniform(2000, 5000),
            'volume_ratio_1m': np.random.uniform(0.8, 1.5),  # High volume ratio
            'price_change_1m': np.random.uniform(-0.01, 0.01),  # Low price movement
            'price_change_5m': np.random.uniform(-0.02, 0.02),
            'price_change_30m': np.random.uniform(-0.05, 0.05),
            'volatility_1m': np.random.uniform(0.001, 0.003),  # Low volatility
            'volatility_5m': np.random.uniform(0.002, 0.006),
            'spread': np.random.uniform(0.5, 2.0),  # Tight spread
            'spread_percentage': np.random.uniform(0.0002, 0.001),
            'order_book_imbalance': np.random.uniform(-0.5, 0.5),  # High imbalance
            'trade_frequency': np.random.uniform(300, 800),  # High frequency
            'large_trade_count': np.random.uniform(15, 50),  # Many large trades
            'buy_sell_imbalance': np.random.uniform(-0.8, 0.8)  # High imbalance
        }
        
        features_list.append(features)
        labels['wash_trading'].append(1)  # Wash trading
        labels['pump_dump'].append(0)
        labels['fake_volume'].append(0)
    
    # Generate pump-and-dump data
    pump_dump_samples = int(num_samples * 0.1)
    for i in range(pump_dump_samples):
        features = {
            'exchange': np.random.choice(['binance', 'coinbase']),
            'symbol': np.random.choice(['BTCUSDT', 'ETHUSDT']),
            'volume_1m': np.random.uniform(1000, 5000),  # High volume
            'volume_5m': np.random.uniform(2000, 8000),
            'volume_30m': np.random.uniform(3000, 12000),
            'volume_ratio_1m': np.random.uniform(0.3, 1.0),
            'price_change_1m': np.random.uniform(0.05, 0.15),  # Strong price increase
            'price_change_5m': np.random.uniform(0.10, 0.30),
            'price_change_30m': np.random.uniform(0.20, 0.60),  # Strong cumulative increase
            'volatility_1m': np.random.uniform(0.01, 0.03),  # High volatility
            'volatility_5m': np.random.uniform(0.02, 0.05),
            'spread': np.random.uniform(1.0, 10.0),  # Wide spread
            'spread_percentage': np.random.uniform(0.002, 0.01),
            'order_book_imbalance': np.random.uniform(0.3, 0.8),  # High buy pressure
            'trade_frequency': np.random.uniform(200, 600),  # High frequency
            'large_trade_count': np.random.uniform(20, 80),
            'buy_sell_imbalance': np.random.uniform(0.6, 0.9)  # Strong buy bias
        }
        
        features_list.append(features)
        labels['wash_trading'].append(0)
        labels['pump_dump'].append(1)  # Pump and dump
        labels['fake_volume'].append(0)
    
    # Generate fake volume data
    fake_volume_samples = int(num_samples * 0.1)
    for i in range(fake_volume_samples):
        features = {
            'exchange': np.random.choice(['binance', 'coinbase']),
            'symbol': np.random.choice(['BTCUSDT', 'ETHUSDT']),
            'volume_1m': np.random.uniform(800, 3000),  # Artificial volume
            'volume_5m': np.random.uniform(1500, 6000),
            'volume_30m': np.random.uniform(2000, 8000),
            'volume_ratio_1m': np.random.uniform(0.2, 0.8),
            'price_change_1m': np.random.uniform(-0.02, 0.02),  # Low price movement despite high volume
            'price_change_5m': np.random.uniform(-0.05, 0.05),
            'price_change_30m': np.random.uniform(-0.10, 0.10),
            'volatility_1m': np.random.uniform(0.001, 0.008),
            'volatility_5m': np.random.uniform(0.003, 0.015),
            'spread': np.random.uniform(3.0, 15.0),  # Wide spread despite high volume
            'spread_percentage': np.random.uniform(0.003, 0.015),
            'order_book_imbalance': np.random.uniform(-0.7, 0.7),  # Arbitrary imbalance
            'trade_frequency': np.random.uniform(80, 300),  # Normal frequency
            'large_trade_count': np.random.uniform(5, 25),  # Moderate large trades
            'buy_sell_imbalance': np.random.uniform(-0.6, 0.6)  # Variable imbalance
        }
        
        features_list.append(features)
        labels['wash_trading'].append(0)
        labels['pump_dump'].append(0)
        labels['fake_volume'].append(1)  # Fake volume
    
    logger.info(f"Generated training data: {len(features_list)} samples")
    logger.info(f"Labels distribution: {dict(map(lambda x: (x, len(labels[x])), labels))}")
    
    return features_list, labels

def evaluate_model_performance(engine: ManipulationDetectionEngine, test_features: List[Dict[str, Any]], test_labels: Dict[str, List[int]]):
    """
    Evaluate model performance on test data
    """
    logger.info("Evaluating model performance...")
    
    performance_metrics = {}
    
    for model_name in ['wash_trading', 'pump_dump', 'fake_volume']:
        if model_name not in test_labels:
            continue
            
        predictions = []
        probabilities = []
        
        for features in test_features:
            try:
                alert_triggered, confidence, risk_level = engine.detectors[model_name].predict(features)
                predictions.append(1 if alert_triggered else 0)
                probabilities.append(confidence)
            except Exception as e:
                logger.error(f"Error predicting {model_name}: {e}")
                predictions.append(0)
                probabilities.append(0.0)
        
        # Calculate metrics
        from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score
        
        y_true = test_labels[model_name]
        y_pred = predictions
        y_prob = probabilities
        
        metrics = {
            'accuracy': accuracy_score(y_true, y_pred),
            'precision': precision_score(y_true, y_pred, zero_division=0),
            'recall': recall_score(y_true, y_pred, zero_division=0),
            'f1_score': f1_score(y_true, y_pred, zero_division=0),
            'auc_score': roc_auc_score(y_true, y_prob) if len(set(y_true)) > 1 else 0.0
        }
        
        performance_metrics[model_name] = metrics
        
        logger.info(f"{model_name} performance:")
        for metric, value in metrics.items():
            logger.info(f"  {metric}: {value:.4f}")
    
    return performance_metrics

def main():
    """Main training pipeline"""
    
    logger.info("Starting model training pipeline...")
    
    # Create output directory
    output_dir = Path(settings.ml.model_registry_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Generate training data
    training_features, training_labels = generate_synthetic_training_data(10000)
    
    # Generate test data
    test_features, test_labels = generate_synthetic_training_data(2000)
    
    # Initialize detection engine
    engine = ManipulationDetectionEngine()
    
    # Train all models
    logger.info("Training manipulation detection models...")
    
    for model_name in ['wash_trading', 'pump_dump', 'fake_volume']:
        if model_name in training_labels:
            try:
                detector = engine.detectors[model_name]
                logger.info(f"Training {model_name} model...")
                
                if model_name == 'wash_trading':
                    # Wash trading uses unsupervised learning (Isolation Forest)
                    detector.train(training_features)
                else:
                    # Pump-and-dump and fake volume use supervised learning
                    detector.train(training_features, training_labels[model_name])
                
                logger.info(f"Successfully trained {model_name} model")
                
            except Exception as e:
                logger.error(f"Failed to train {model_name} model: {e}")
    
    # Evaluate model performance
    performance_metrics = evaluate_model_performance(engine, test_features, test_labels)
    
    # Save performance metrics
    metrics_file = output_dir / "performance_metrics.json"
    with open(metrics_file, 'w') as f:
        json.dump(performance_metrics, f, indent=2, default=str)
    
    logger.info(f"Saved performance metrics to {metrics_file}")
    
    # Save training summary
    summary = {
        'training_completed': datetime.now().isoformat(),
        'total_samples': len(training_features),
        'training_labels_distribution': {
            model: sum(labels) for model, labels in training_labels.items()
        },
        'performance_metrics': performance_metrics
    }
    
    summary_file = output_dir / "training_summary.json"
    with open(summary_file, 'w') as f:
        json.dump(summary, f, indent=2, default=str)
    
    logger.info(f"Saved training summary to {summary_file}")
    logger.info("Model training pipeline completed successfully")
    
    # Log final performance summary
    logger.info("="*60)
    logger.info("FINAL MODEL PERFORMANCE SUMMARY")
    logger.info("="*60)
    
    for model_name, metrics in performance_metrics.items():
        logger.info(f"\n{model_name.upper()} MODEL:")
        for metric, value in metrics.items():
            logger.info(f"  {metric}: {value:.4f}")
    
    logger.info("="*60)

if __name__ == "__main__":
    main()
