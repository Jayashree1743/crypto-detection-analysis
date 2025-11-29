"""
ML Models for Cryptocurrency Market Manipulation Detection
Includes models for wash trading, pump-and-dump schemes, and fake volume detection
"""
import numpy as np
import pandas as pd
from typing import Dict, List, Any, Tuple, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass
import joblib
import json
import logging
from pathlib import Path

from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.preprocessing import StandardScaler, RobustScaler
from sklearn.metrics import classification_report, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.feature_selection import SelectKBest, f_classif
import xgboost as xgb
import warnings
warnings.filterwarnings('ignore')

from config.settings import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class ManipulationAlert:
    """Manipulation detection alert"""
    exchange: str
    symbol: str
    timestamp: datetime
    manipulation_type: str
    confidence_score: float
    risk_level: str  # 'low', 'medium', 'high', 'critical'
    features: Dict[str, float]
    description: str

class ManipulationDetector:
    """Base class for manipulation detection models"""
    
    def __init__(self, model_type: str):
        self.model_type = model_type
        self.model = None
        self.scaler = None
        self.feature_selector = None
        self.is_trained = False
        self.model_path = Path(settings.ml.model_registry_path) / model_type
        self.model_path.mkdir(parents=True, exist_ok=True)
    
    def preprocess_features(self, features: pd.DataFrame) -> np.ndarray:
        """Preprocess features for model inference"""
        
        # Handle missing values
        features = features.fillna(0)
        
        # Apply scaling
        if self.scaler is not None:
            features_scaled = self.scaler.transform(features)
        else:
            features_scaled = features.values
        
        # Apply feature selection
        if self.feature_selector is not None:
            features_scaled = self.feature_selector.transform(features_scaled)
        
        return features_scaled
    
    def save_model(self):
        """Save model to disk"""
        try:
            model_data = {
                'model': self.model,
                'scaler': self.scaler,
                'feature_selector': self.feature_selector,
                'is_trained': self.is_trained,
                'model_type': self.model_type,
                'saved_at': datetime.now().isoformat()
            }
            
            joblib.dump(model_data, self.model_path / 'model.joblib')
            logger.info(f"Saved {self.model_type} model to {self.model_path}")
            
        except Exception as e:
            logger.error(f"Failed to save {self.model_type} model: {e}")
    
    def load_model(self) -> bool:
        """Load model from disk"""
        try:
            model_file = self.model_path / 'model.joblib'
            if model_file.exists():
                model_data = joblib.load(model_file)
                self.model = model_data['model']
                self.scaler = model_data['scaler']
                self.feature_selector = model_data['feature_selector']
                self.is_trained = model_data['is_trained']
                logger.info(f"Loaded {self.model_type} model from {self.model_path}")
                return True
            else:
                logger.warning(f"No saved model found for {self.model_type}")
                return False
                
        except Exception as e:
            logger.error(f"Failed to load {self.model_type} model: {e}")
            return False

class WashTradingDetector(ManipulationDetector):
    """Detects wash trading patterns"""
    
    def __init__(self):
        super().__init__("wash_trading")
        self.model = IsolationForest(
            contamination=0.1,  # Expected proportion of wash trading
            random_state=42,
            n_estimators=100,
            max_samples='auto'
        )
        self.scaler = RobustScaler()
    
    def extract_features(self, features: Dict[str, Any]) -> pd.DataFrame:
        """Extract features specific to wash trading detection"""
        
        # Wash trading features
        wash_trading_features = {
            'volume_ratio_1m': features.get('volume_ratio_1m', 0),
            'trade_frequency': features.get('trade_frequency', 0),
            'buy_sell_imbalance': abs(features.get('buy_sell_imbalance', 0)),
            'large_trade_count': features.get('large_trade_count', 0),
            'price_change_1m': abs(features.get('price_change_1m', 0)),
            'spread': features.get('spread', 0),
            'volatility_1m': features.get('volatility_1m', 0),
            'order_book_imbalance': abs(features.get('order_book_imbalance', 0))
        }
        
        # Add derived features
        wash_trading_features.update({
            'volume_concentration': self._calculate_volume_concentration(features),
            'price_stability': self._calculate_price_stability(features),
            'trade_velocity': self._calculate_trade_velocity(features),
            'liquidity_mismatch': self._calculate_liquidity_mismatch(features)
        })
        
        return pd.DataFrame([wash_trading_features])
    
    def _calculate_volume_concentration(self, features: Dict[str, Any]) -> float:
        """Calculate if volume is concentrated in short time periods"""
        volume_1m = features.get('volume_1m', 0)
        volume_5m = features.get('volume_5m', 1)
        
        if volume_5m > 0:
            return min(volume_1m / (volume_5m / 5), 5.0)  # Cap at 5x
        return 0
    
    def _calculate_price_stability(self, features: Dict[str, Any]) -> float:
        """Calculate price stability (inverse of volatility)"""
        price_change_1m = features.get('price_change_1m', 0)
        volatility = features.get('volatility_1m', 0)
        
        if volatility > 0:
            return min(price_change_1m / volatility, 3.0)
        return 0
    
    def _calculate_trade_velocity(self, features: Dict[str, Any]) -> float:
        """Calculate trade velocity pattern"""
        frequency = features.get('trade_frequency', 0)
        large_trades = features.get('large_trade_count', 0)
        
        return min(large_trades / max(frequency, 1), 1.0)
    
    def _calculate_liquidity_mismatch(self, features: Dict[str, Any]) -> float:
        """Calculate liquidity mismatch indicators"""
        spread = features.get('spread', 0)
        volume_1m = features.get('volume_1m', 0)
        
        if volume_1m > 0:
            return min(spread * volume_1m, 10.0)
        return 0
    
    def train(self, historical_data: List[Dict[str, Any]], labels: List[int] = None):
        """Train the wash trading detection model"""
        logger.info("Training wash trading detection model...")
        
        # Extract features from historical data
        feature_dfs = []
        for data_point in historical_data:
            features = self.extract_features(data_point)
            feature_dfs.append(features)
        
        # Combine all features
        features_df = pd.concat(feature_dfs, ignore_index=True)
        
        # Scale features
        features_scaled = self.scaler.fit_transform(features_df)
        
        # Train isolation forest (unsupervised)
        self.model.fit(features_scaled)
        
        # If labels provided, we could train a supervised model
        if labels and len(labels) == len(historical_data):
            # Train XGBoost as supervised model for comparison
            X_train, X_test, y_train, y_test = train_test_split(
                features_scaled, labels, test_size=0.2, random_state=42
            )
            
            self.supervised_model = xgb.XGBClassifier(
                n_estimators=100,
                max_depth=6,
                learning_rate=0.1,
                random_state=42
            )
            self.supervised_model.fit(X_train, y_train)
            
            # Evaluate
            y_pred = self.supervised_model.predict(X_test)
            y_pred_proba = self.supervised_model.predict_proba(X_test)[:, 1]
            
            logger.info("Supervised model performance:")
            logger.info(f"ROC AUC: {roc_auc_score(y_test, y_pred_proba):.4f}")
            logger.info(classification_report(y_test, y_pred))
        
        self.is_trained = True
        self.save_model()
        logger.info("Wash trading detection model training completed")
    
    def predict(self, features: Dict[str, Any]) -> Tuple[bool, float, str]:
        """Predict if current features indicate wash trading"""
        
        if not self.is_trained:
            logger.warning("Model not trained, attempting to load...")
            if not self.load_model():
                raise ValueError("Model not trained and cannot be loaded")
        
        # Extract features
        features_df = self.extract_features(features)
        
        # Preprocess
        features_scaled = self.preprocess_features(features_df)
        
        # Predict anomaly
        anomaly_score = self.model.decision_function(features_scaled)[0]
        is_anomaly = self.model.predict(features_scaled)[0] == -1
        
        # Calculate confidence
        confidence = abs(anomaly_score) / 2  # Normalize to [0, 1]
        
        # Determine risk level
        if confidence > 0.8:
            risk_level = "high"
        elif confidence > 0.6:
            risk_level = "medium"
        elif confidence > 0.4:
            risk_level = "low"
        else:
            risk_level = "minimal"
        
        return is_anomaly, confidence, risk_level

class PumpDumpDetector(ManipulationDetector):
    """Detects pump and dump schemes"""
    
    def __init__(self):
        super().__init__("pump_dump")
        self.model = xgb.XGBClassifier(
            n_estimators=200,
            max_depth=8,
            learning_rate=0.1,
            random_state=42,
            eval_metric='logloss'
        )
        self.scaler = StandardScaler()
    
    def extract_features(self, features: Dict[str, Any]) -> pd.DataFrame:
        """Extract features specific to pump-and-dump detection"""
        
        # Pump and dump features
        pump_dump_features = {
            'price_change_30m': features.get('price_change_30m', 0),
            'price_change_5m': features.get('price_change_5m', 0),
            'volume_30m': features.get('volume_30m', 0),
            'volume_5m': features.get('volume_5m', 0),
            'volume_ratio_1m': features.get('volume_ratio_1m', 0),
            'volatility_5m': features.get('volatility_5m', 0),
            'trade_frequency': features.get('trade_frequency', 0),
            'buy_sell_imbalance': features.get('buy_sell_imbalance', 0)
        }
        
        # Add derived features
        pump_dump_features.update({
            'volume_acceleration': self._calculate_volume_acceleration(features),
            'price_acceleration': self._calculate_price_acceleration(features),
            'momentum': self._calculate_momentum(features),
            'exhaustion': self._calculate_exhaustion(features)
        })
        
        return pd.DataFrame([pump_dump_features])
    
    def _calculate_volume_acceleration(self, features: Dict[str, Any]) -> float:
        """Calculate if volume is accelerating rapidly"""
        volume_30m = features.get('volume_30m', 0)
        volume_5m = features.get('volume_5m', 1)
        
        if volume_5m > 0:
            return min((volume_30m / volume_5m) / 6, 5.0)  # Expected 6x in 30m vs 5m
        return 0
    
    def _calculate_price_acceleration(self, features: Dict[str, Any]) -> float:
        """Calculate price acceleration pattern"""
        change_30m = features.get('price_change_30m', 0)
        change_5m = features.get('price_change_5m', 0)
        
        if abs(change_5m) > 0:
            return min(abs(change_30m) / abs(change_5m), 3.0)
        return 0
    
    def _calculate_momentum(self, features: Dict[str, Any]) -> float:
        """Calculate price momentum"""
        change_5m = features.get('price_change_5m', 0)
        change_1m = features.get('price_change_1m', 0)
        
        return (change_5m + change_1m) / 2
    
    def _calculate_exhaustion(self, features: Dict[str, Any]) -> float:
        """Calculate if price movement shows exhaustion"""
        volatility = features.get('volatility_5m', 0)
        imbalance = features.get('buy_sell_imbalance', 0)
        
        return min(volatility * abs(imbalance), 2.0)
    
    def train(self, historical_data: List[Dict[str, Any]], labels: List[int]):
        """Train the pump-and-dump detection model"""
        logger.info("Training pump-and-dump detection model...")
        
        # Extract features from historical data
        feature_dfs = []
        for data_point in historical_data:
            features = self.extract_features(data_point)
            feature_dfs.append(features)
        
        # Combine all features
        features_df = pd.concat(feature_dfs, ignore_index=True)
        
        # Scale features
        features_scaled = self.scaler.fit_transform(features_df)
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            features_scaled, labels, test_size=0.2, random_state=42, stratify=labels
        )
        
        # Train model
        self.model.fit(X_train, y_train)
        
        # Evaluate
        y_pred = self.model.predict(X_test)
        y_pred_proba = self.model.predict_proba(X_test)[:, 1]
        
        logger.info("Pump-and-dump detection model performance:")
        logger.info(f"ROC AUC: {roc_auc_score(y_test, y_pred_proba):.4f}")
        logger.info(classification_report(y_test, y_pred))
        
        self.is_trained = True
        self.save_model()
        logger.info("Pump-and-dump detection model training completed")
    
    def predict(self, features: Dict[str, Any]) -> Tuple[bool, float, str]:
        """Predict if current features indicate pump-and-dump"""
        
        if not self.is_trained:
            logger.warning("Model not trained, attempting to load...")
            if not self.load_model():
                raise ValueError("Model not trained and cannot be loaded")
        
        # Extract features
        features_df = self.extract_features(features)
        
        # Preprocess
        features_scaled = self.preprocess_features(features_df)
        
        # Predict
        prediction = self.model.predict(features_scaled)[0]
        probability = self.model.predict_proba(features_scaled)[0, 1]
        
        # Determine risk level
        if probability > 0.8:
            risk_level = "critical"
        elif probability > 0.6:
            risk_level = "high"
        elif probability > 0.4:
            risk_level = "medium"
        else:
            risk_level = "low"
        
        return bool(prediction), float(probability), risk_level

class FakeVolumeDetector(ManipulationDetector):
    """Detects fake volume generation"""
    
    def __init__(self):
        super().__init__("fake_volume")
        self.model = RandomForestClassifier(
            n_estimators=200,
            max_depth=10,
            random_state=42,
            class_weight='balanced'
        )
        self.scaler = RobustScaler()
        self.feature_selector = SelectKBest(f_classif, k=15)  # Select top 15 features
    
    def extract_features(self, features: Dict[str, Any]) -> pd.DataFrame:
        """Extract features specific to fake volume detection"""
        
        # Fake volume features
        fake_volume_features = {
            'volume_30m': features.get('volume_30m', 0),
            'trade_frequency': features.get('trade_frequency', 0),
            'spread': features.get('spread', 0),
            'spread_percentage': features.get('spread_percentage', 0),
            'order_book_imbalance': features.get('order_book_imbalance', 0),
            'price_change_30m': features.get('price_change_30m', 0),
            'volatility_5m': features.get('volatility_5m', 0),
            'large_trade_count': features.get('large_trade_count', 0),
            'buy_sell_imbalance': features.get('buy_sell_imbalance', 0)
        }
        
        # Add derived features
        fake_volume_features.update({
            'volume_liquidity_ratio': self._calculate_volume_liquidity_ratio(features),
            'spread_volume_correlation': self._calculate_spread_volume_correlation(features),
            'volume_sustainability': self._calculate_volume_sustainability(features),
            'liquidity_depth': self._calculate_liquidity_depth(features)
        })
        
        return pd.DataFrame([fake_volume_features])
    
    def _calculate_volume_liquidity_ratio(self, features: Dict[str, Any]) -> float:
        """Calculate ratio of volume to available liquidity"""
        volume = features.get('volume_30m', 0)
        spread = features.get('spread', 0)
        
        if spread > 0:
            return min(volume / spread, 100.0)
        return 0
    
    def _calculate_spread_volume_correlation(self, features: Dict[str, Any]) -> float:
        """Calculate correlation between spread and volume"""
        spread = features.get('spread', 0)
        volume = features.get('volume_30m', 1)
        
        # High spread with high volume might indicate fake volume
        if volume > 0:
            return min(spread * volume, 10.0)
        return 0
    
    def _calculate_volume_sustainability(self, features: Dict[str, Any]) -> float:
        """Calculate if volume levels are sustainable"""
        volume_30m = features.get('volume_30m', 0)
        volatility = features.get('volatility_5m', 0)
        
        if volatility > 0:
            return min(volume_30m / (volatility * 1000), 5.0)
        return 0
    
    def _calculate_liquidity_depth(self, features: Dict[str, Any]) -> float:
        """Calculate market liquidity depth"""
        spread = features.get('spread', 0)
        imbalance = features.get('order_book_imbalance', 0)
        
        # Low spread with high imbalance might indicate fake liquidity
        return spread * abs(imbalance)
    
    def train(self, historical_data: List[Dict[str, Any]], labels: List[int]):
        """Train the fake volume detection model"""
        logger.info("Training fake volume detection model...")
        
        # Extract features from historical data
        feature_dfs = []
        for data_point in historical_data:
            features = self.extract_features(data_point)
            feature_dfs.append(features)
        
        # Combine all features
        features_df = pd.concat(feature_dfs, ignore_index=True)
        
        # Scale features
        features_scaled = self.scaler.fit_transform(features_df)
        
        # Apply feature selection
        features_selected = self.feature_selector.fit_transform(features_scaled, labels)
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            features_selected, labels, test_size=0.2, random_state=42, stratify=labels
        )
        
        # Train model
        self.model.fit(X_train, y_train)
        
        # Evaluate
        y_pred = self.model.predict(X_test)
        y_pred_proba = self.model.predict_proba(X_test)[:, 1]
        
        logger.info("Fake volume detection model performance:")
        logger.info(f"ROC AUC: {roc_auc_score(y_test, y_pred_proba):.4f}")
        logger.info(classification_report(y_test, y_pred))
        
        # Feature importance
        feature_names = [
            'volume_30m', 'trade_frequency', 'spread', 'spread_percentage',
            'order_book_imbalance', 'price_change_30m', 'volatility_5m',
            'large_trade_count', 'buy_sell_imbalance', 'volume_liquidity_ratio',
            'spread_volume_correlation', 'volume_sustainability', 'liquidity_depth'
        ]
        
        importance = self.model.feature_importances_
        selected_features = np.array(feature_names)[self.feature_selector.get_support()]
        
        logger.info("Top feature importances:")
        for feature, imp in zip(selected_features, self.model.feature_importances_):
            logger.info(f"{feature}: {imp:.4f}")
        
        self.is_trained = True
        self.save_model()
        logger.info("Fake volume detection model training completed")
    
    def predict(self, features: Dict[str, Any]) -> Tuple[bool, float, str]:
        """Predict if current features indicate fake volume"""
        
        if not self.is_trained:
            logger.warning("Model not trained, attempting to load...")
            if not self.load_model():
                raise ValueError("Model not trained and cannot be loaded")
        
        # Extract features
        features_df = self.extract_features(features)
        
        # Preprocess
        features_scaled = self.scaler.transform(features_df)
        features_selected = self.feature_selector.transform(features_scaled)
        
        # Predict
        prediction = self.model.predict(features_selected)[0]
        probability = self.model.predict_proba(features_selected)[0, 1]
        
        # Determine risk level
        if probability > 0.8:
            risk_level = "high"
        elif probability > 0.6:
            risk_level = "medium"
        elif probability > 0.4:
            risk_level = "low"
        else:
            risk_level = "minimal"
        
        return bool(prediction), float(probability), risk_level

class ManipulationDetectionEngine:
    """Main manipulation detection engine"""
    
    def __init__(self):
        self.detectors = {
            'wash_trading': WashTradingDetector(),
            'pump_dump': PumpDumpDetector(),
            'fake_volume': FakeVolumeDetector()
        }
        
        # Load pre-trained models
        for name, detector in self.detectors.items():
            detector.load_model()
    
    def detect_manipulation(self, features: Dict[str, Any]) -> List[ManipulationAlert]:
        """Detect all types of manipulation"""
        
        alerts = []
        
        for manipulation_type, detector in self.detectors.items():
            try:
                is_detected, confidence, risk_level = detector.predict(features)
                
                if is_detected:
                    alert = ManipulationAlert(
                        exchange=features.get('exchange', 'unknown'),
                        symbol=features.get('symbol', 'unknown'),
                        timestamp=datetime.now(),
                        manipulation_type=manipulation_type,
                        confidence_score=confidence,
                        risk_level=risk_level,
                        features=features,
                        description=self._generate_description(manipulation_type, confidence, risk_level)
                    )
                    alerts.append(alert)
                    
            except Exception as e:
                logger.error(f"Error in {manipulation_type} detection: {e}")
        
        return alerts
    
    def _generate_description(self, manipulation_type: str, confidence: float, risk_level: str) -> str:
        """Generate human-readable description of the manipulation alert"""
        
        descriptions = {
            'wash_trading': {
                'high': f"High confidence wash trading detected (confidence: {confidence:.2f}). Unusual trading patterns indicate potential market manipulation.",
                'medium': f"Medium confidence wash trading detected (confidence: {confidence:.2f}). Trading patterns warrant monitoring.",
                'low': f"Low confidence wash trading detected (confidence: {confidence:.2f}). Minor irregularities in trading behavior."
            },
            'pump_dump': {
                'critical': f"Critical pump-and-dump scheme detected (confidence: {confidence:.2f}). Rapid price increase with suspicious volume patterns.",
                'high': f"High confidence pump-and-dump detected (confidence: {confidence:.2f}). Unusual price and volume acceleration patterns.",
                'medium': f"Medium confidence pump-and-dump activity (confidence: {confidence:.2f}). Price movements show some manipulation characteristics."
            },
            'fake_volume': {
                'high': f"High confidence fake volume detected (confidence: {confidence:.2f}). Volume levels appear artificially inflated.",
                'medium': f"Medium confidence fake volume detected (confidence: {confidence:.2f}). Volume patterns show some irregularities.",
                'low': f"Low confidence fake volume detected (confidence: {confidence:.2f}). Minor volume anomalies detected."
            }
        }
        
        return descriptions.get(manipulation_type, {}).get(risk_level, "Unknown manipulation type detected")
    
    def batch_train(self, historical_data: List[Dict[str, Any]], labels: Dict[str, List[int]]):
        """Train all detectors with historical data"""
        
        for manipulation_type, detector in self.detectors.items():
            if manipulation_type in labels:
                try:
                    detector.train(historical_data, labels[manipulation_type])
                except Exception as e:
                    logger.error(f"Failed to train {manipulation_type} detector: {e}")
            else:
                logger.warning(f"No labels provided for {manipulation_type}")

# Example usage and testing
def test_manipulation_detection():
    """Test the manipulation detection system"""
    
    # Sample features
    sample_features = {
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
    
    # Initialize detection engine
    engine = ManipulationDetectionEngine()
    
    # Test detection
    alerts = engine.detect_manipulation(sample_features)
    
    # Print results
    for alert in alerts:
        print(f"Alert: {alert.manipulation_type}")
        print(f"Risk Level: {alert.risk_level}")
        print(f"Confidence: {alert.confidence_score:.2f}")
        print(f"Description: {alert.description}")
        print("-" * 50)

if __name__ == "__main__":
    test_manipulation_detection()
