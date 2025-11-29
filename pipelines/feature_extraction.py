"""
Streaming Data Processing Layer using PySpark Structured Streaming
Processes real-time data from Kafka and extracts features for manipulation detection
"""
import os
import json
import logging
from typing import List, Dict, Any, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict

import pyspark.sql.functions as F
from pyspark.sql import SparkSession, DataFrame
from pyspark.sql.types import StructType, StructField, StringType, DoubleType, TimestampType, LongType
from pyspark.sql.window import Window
from pyspark.sql.streaming import StreamingQuery
from redis import Redis

from config.settings import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class FeatureVector:
    """Feature vector for manipulation detection"""
    exchange: str
    symbol: str
    timestamp: datetime
    
    # Volume features
    volume_1m: float
    volume_5m: float
    volume_30m: float
    volume_ratio_1m: float
    
    # Price features
    price_change_1m: float
    price_change_5m: float
    price_change_30m: float
    volatility_1m: float
    volatility_5m: float
    
    # Order book features
    spread: float
    spread_percentage: float
    order_book_imbalance: float
    bid_ask_ratio: float
    
    # Trade patterns
    trade_frequency: float
    large_trade_count: float
    buy_sell_imbalance: float
    
    # Social features (if available)
    social_sentiment: float = 0.0
    news_volume: float = 0.0

class SparkStreamingProcessor:
    """Spark Structured Streaming processor for real-time feature extraction"""
    
    def __init__(self):
        self.spark = self._create_spark_session()
        self.redis_client = self._init_redis_client()
        
    def _create_spark_session(self) -> SparkSession:
        """Create Spark session with optimized configurations"""
        return SparkSession.builder \
            .appName("CryptoManipulationDetector") \
            .config("spark.sql.streaming.checkpointLocation", "/tmp/checkpoint") \
            .config("spark.sql.adaptive.enabled", "true") \
            .config("spark.sql.adaptive.coalescePartitions.enabled", "true") \
            .config("spark.sql.streaming.forceDeleteTempCheckpointLocation", "true") \
            .config("spark.serializer", "org.apache.spark.serializer.KryoSerializer") \
            .config("spark.sql.execution.arrow.pyspark.enabled", "true") \
            .getOrCreate()
    
    def _init_redis_client(self) -> Redis:
        """Initialize Redis client for feature caching"""
        try:
            return Redis(
                host=settings.redis.host,
                port=settings.redis.port,
                db=settings.redis.db,
                decode_responses=False  # Keep as bytes for performance
            )
        except Exception as e:
            logger.error(f"Failed to initialize Redis client: {e}")
            return None
    
    def define_schemas(self) -> Dict[str, StructType]:
        """Define schemas for incoming Kafka messages"""
        
        trade_schema = StructType([
            StructField("exchange", StringType(), True),
            StructField("symbol", StringType(), True),
            StructField("timestamp", TimestampType(), True),
            StructField("price", DoubleType(), True),
            StructField("quantity", DoubleType(), True),
            StructField("side", StringType(), True),
            StructField("trade_id", StringType(), True),
            StructField("user_id", StringType(), True)
        ])
        
        orderbook_schema = StructType([
            StructField("exchange", StringType(), True),
            StructField("symbol", StringType(), True),
            StructField("timestamp", TimestampType(), True),
            StructField("bids", StringType(), True),  # JSON string
            StructField("asks", StringType(), True),  # JSON string
            StructField("sequence", LongType(), True),
            StructField("user_id", StringType(), True)
        ])
        
        return {
            "trades": trade_schema,
            "orderbook": orderbook_schema
        }
    
    def parse_kafka_stream(self, topic: str, schema: StructType) -> DataFrame:
        """Parse Kafka stream with schema validation"""
        
        # Read from Kafka
        kafka_df = self.spark \
            .readStream \
            .format("kafka") \
            .option("kafka.bootstrap.servers", ",".join(settings.kafka.bootstrap_servers)) \
            .option("subscribe", topic) \
            .option("startingOffsets", "latest") \
            .option("failOnDataLoss", "false") \
            .load()
        
        # Parse JSON and apply schema
        parsed_df = kafka_df.select(
            F.from_json(F.col("value").cast("string"), schema).alias("data"),
            F.col("timestamp").alias("kafka_timestamp")
        ).select("data.*", "kafka_timestamp")
        
        return parsed_df
    
    def process_trade_stream(self) -> DataFrame:
        """Process real-time trade data stream"""
        
        logger.info("Starting trade stream processing...")
        
        # Parse trade stream
        trade_schema = self.define_schemas()["trades"]
        trades_df = self.parse_kafka_stream("crypto-trades", trade_schema)
        
        # Extract features from trades
        processed_trades = trades_df.select(
            F.col("exchange"),
            F.col("symbol"),
            F.col("timestamp"),
            F.col("price"),
            F.col("quantity"),
            F.col("side"),
            F.col("trade_id"),
            F.col("user_id")
        )
        
        # Add time windows for aggregation
        windowed_trades = processed_trades \
            .withColumn("window_1m", F.window(F.col("timestamp"), "1 minute")) \
            .withColumn("window_5m", F.window(F.col("timestamp"), "5 minutes")) \
            .withColumn("window_30m", F.window(F.col("timestamp"), "30 minutes"))
        
        return windowed_trades
    
    def process_orderbook_stream(self) -> DataFrame:
        """Process real-time order book data stream"""
        
        logger.info("Starting orderbook stream processing...")
        
        # Parse orderbook stream
        orderbook_schema = self.define_schemas()["orderbook"]
        orderbook_df = self.parse_kafka_stream("crypto-orderbook", orderbook_schema)
        
        # Parse bid/ask arrays from JSON
        parsed_df = orderbook_df.select(
            F.col("exchange"),
            F.col("symbol"),
            F.col("timestamp"),
            F.from_json(F.col("bids"), "array<array<string>>").alias("bids"),
            F.from_json(F.col("asks"), "array<array<string>>").alias("asks"),
            F.col("sequence")
        )
        
        # Extract best bid/ask prices
        orderbook_features = parsed_df.select(
            F.col("exchange"),
            F.col("symbol"),
            F.col("timestamp"),
            F.expr("bids[0][0]").cast("double").alias("best_bid"),
            F.expr("bids[0][1]").cast("double").alias("best_bid_qty"),
            F.expr("asks[0][0]").cast("double").alias("best_ask"),
            F.expr("asks[0][1]").cast("double").alias("best_ask_qty")
        )
        
        # Calculate derived features
        orderbook_features = orderbook_features.select(
            "*",
            (F.col("best_ask") - F.col("best_bid")).alias("spread"),
            ((F.col("best_ask") - F.col("best_bid")) / F.col("best_bid") * 100).alias("spread_percentage"),
            ((F.col("best_bid_qty") - F.col("best_ask_qty")) / (F.col("best_bid_qty") + F.col("best_ask_qty"))).alias("order_book_imbalance")
        )
        
        return orderbook_features
    
    def calculate_volume_features(self, trades_df: DataFrame) -> DataFrame:
        """Calculate volume-based features"""
        
        # Volume aggregations
        volume_1m = trades_df \
            .groupBy("exchange", "symbol", "window_1m") \
            .agg(
                F.sum("quantity").alias("volume_1m")
            )
        
        volume_5m = trades_df \
            .groupBy("exchange", "symbol", "window_5m") \
            .agg(
                F.sum("quantity").alias("volume_5m")
            )
        
        volume_30m = trades_df \
            .groupBy("exchange", "symbol", "window_30m") \
            .agg(
                F.sum("quantity").alias("volume_30m")
            )
        
        return volume_1m, volume_5m, volume_30m
    
    def calculate_price_features(self, trades_df: DataFrame) -> DataFrame:
        """Calculate price-based features"""
        
        # Calculate price changes over time windows
        window_1m = Window.partitionBy("exchange", "symbol").orderBy("timestamp").rangeBetween(-60, 0)
        window_5m = Window.partitionBy("exchange", "symbol").orderBy("timestamp").rangeBetween(-300, 0)
        window_30m = Window.partitionBy("exchange", "symbol").orderBy("timestamp").rangeBetween(-1800, 0)
        
        price_features = trades_df \
            .withColumn("price_1m_ago", F.lag("price", 60).over(window_1m)) \
            .withColumn("price_5m_ago", F.lag("price", 300).over(window_5m)) \
            .withColumn("price_30m_ago", F.lag("price", 1800).over(window_30m)) \
            .withColumn("price_change_1m", (F.col("price") - F.col("price_1m_ago")) / F.col("price_1m_ago")) \
            .withColumn("price_change_5m", (F.col("price") - F.col("price_5m_ago")) / F.col("price_5m_ago")) \
            .withColumn("price_change_30m", (F.col("price") - F.col("price_30m_ago")) / F.col("price_30m_ago")) \
            .withColumn("volatility_1m", F.stddev("price").over(window_1m)) \
            .withColumn("volatility_5m", F.stddev("price").over(window_5m))
        
        return price_features
    
    def calculate_trade_pattern_features(self, trades_df: DataFrame) -> DataFrame:
        """Calculate trade pattern features for manipulation detection"""
        
        # Trade frequency
        trade_frequency = trades_df \
            .groupBy("exchange", "symbol", F.window("timestamp", "1 minute")) \
            .agg(
                F.count("*").alias("trade_count"),
                F.sum(F.when(F.col("side") == "buy", 1).otherwise(0)).alias("buy_count"),
                F.sum(F.when(F.col("side") == "sell", 1).otherwise(0)).alias("sell_count")
            )
        
        # Buy/sell imbalance
        trade_frequency = trade_frequency.withColumn(
            "buy_sell_imbalance",
            (F.col("buy_count") - F.col("sell_count")) / (F.col("buy_count") + F.col("sell_count"))
        )
        
        # Large trades (potential wash trading indicator)
        large_trades = trades_df \
            .groupBy("exchange", "symbol", F.window("timestamp", "5 minutes")) \
            .agg(
                F.count(F.when(F.col("quantity") > F.approxQuantile("quantity", [0.95], 0.01)[0], 1)).alias("large_trade_count")
            )
        
        return trade_frequency, large_trades
    
    def merge_features(self, trades_df: DataFrame, orderbook_df: DataFrame) -> DataFrame:
        """Merge all features into final feature vector"""
        
        # Calculate all feature sets
        volume_1m, volume_5m, volume_30m = self.calculate_volume_features(trades_df)
        price_features = self.calculate_price_features(trades_df)
        trade_frequency, large_trades = self.calculate_trade_pattern_features(trades_df)
        
        # Join features on exchange, symbol, and time window
        features_df = price_features \
            .join(volume_1m, ["exchange", "symbol", "window_1m"], "left") \
            .join(volume_5m, ["exchange", "symbol", "window_5m"], "left") \
            .join(volume_30m, ["exchange", "symbol", "window_30m"], "left") \
            .join(trade_frequency, ["exchange", "symbol", "window"], "left") \
            .join(large_trades, ["exchange", "symbol", "window"], "left")
        
        # Add order book features
        orderbook_windows = orderbook_df \
            .withColumn("window", F.window("timestamp", "1 minute"))
        
        features_df = features_df \
            .join(orderbook_windows.select(
                "exchange", "symbol", "window",
                "spread", "spread_percentage", "order_book_imbalance"
            ), ["exchange", "symbol", "window"], "left")
        
        # Calculate volume ratios
        features_df = features_df \
            .withColumn("volume_ratio_1m", F.col("volume_1m") / F.col("volume_5m"))
        
        return features_df
    
    def cache_features(self, features_df: DataFrame):
        """Cache features in Redis for real-time access"""
        
        def process_batch(batch_df: DataFrame, batch_id: int):
            try:
                # Convert to Pandas for Redis caching
                pandas_df = batch_df.toPandas()
                
                for _, row in pandas_df.iterrows():
                    feature_key = f"features:{row['exchange']}:{row['symbol']}:{row['window'].start.strftime('%Y%m%d%H%M%S')}"
                    
                    # Convert to dict for Redis storage
                    feature_dict = row.to_dict()
                    feature_dict['timestamp'] = row['window'].start.isoformat()
                    
                    if self.redis_client:
                        try:
                            self.redis_client.hset(
                                feature_key,
                                mapping={
                                    k: str(v).encode('utf-8') if v is not None else b''
                                    for k, v in feature_dict.items()
                                }
                            )
                            # Set TTL to 5 minutes
                            self.redis_client.expire(feature_key, 300)
                        except Exception as e:
                            logger.error(f"Failed to cache features: {e}")
                
                logger.info(f"Processed batch {batch_id} with {len(pandas_df)} rows")
                
            except Exception as e:
                logger.error(f"Error processing batch {batch_id}: {e}")
        
        return process_batch
    
    def write_to_kafka(self, features_df: DataFrame) -> StreamingQuery:
        """Write processed features back to Kafka for ML inference"""
        
        def process_batch_for_kafka(batch_df: DataFrame, batch_id: int):
            try:
                # Convert feature vector to JSON for Kafka
                pandas_df = batch_df.toPandas()
                
                for _, row in pandas_df.iterrows():
                    feature_vector = FeatureVector(
                        exchange=row['exchange'],
                        symbol=row['symbol'],
                        timestamp=row['window'].start,
                        volume_1m=float(row['volume_1m'] or 0),
                        volume_5m=float(row['volume_5m'] or 0),
                        volume_30m=float(row['volume_30m'] or 0),
                        volume_ratio_1m=float(row['volume_ratio_1m'] or 0),
                        price_change_1m=float(row['price_change_1m'] or 0),
                        price_change_5m=float(row['price_change_5m'] or 0),
                        price_change_30m=float(row['price_change_30m'] or 0),
                        volatility_1m=float(row['volatility_1m'] or 0),
                        volatility_5m=float(row['volatility_5m'] or 0),
                        spread=float(row['spread'] or 0),
                        spread_percentage=float(row['spread_percentage'] or 0),
                        order_book_imbalance=float(row['order_book_imbalance'] or 0),
                        trade_frequency=float(row['trade_count'] or 0),
                        large_trade_count=float(row['large_trade_count'] or 0),
                        buy_sell_imbalance=float(row['buy_sell_imbalance'] or 0)
                    )
                    
                    # Publish to Kafka for ML inference
                    feature_json = json.dumps(asdict(feature_vector), default=str)
                    
                    # This would need a Kafka producer in the batch function
                    # For now, just log the feature
                    logger.info(f"Feature vector created: {feature_vector.exchange}-{feature_vector.symbol}")
                
            except Exception as e:
                logger.error(f"Error in batch processing for Kafka: {e}")
        
        return process_batch_for_kafka
    
    def start_feature_extraction_pipeline(self) -> StreamingQuery:
        """Start the complete feature extraction pipeline"""
        
        logger.info("Starting feature extraction pipeline...")
        
        # Process streams
        trades_df = self.process_trade_stream()
        orderbook_df = self.process_orderbook_stream()
        
        # Merge features
        features_df = self.merge_features(trades_df, orderbook_df)
        
        # Cache features in Redis
        cache_query = features_df.writeStream \
            .foreachBatch(self.cache_features(features_df)) \
            .outputMode("update") \
            .option("checkpointLocation", "/tmp/checkpoint/cache") \
            .trigger(processingTime="30 seconds") \
            .start()
        
        # Write features to Kafka for ML inference
        kafka_query = features_df.writeStream \
            .foreachBatch(self.write_to_kafka(features_df)) \
            .outputMode("update") \
            .option("checkpointLocation", "/tmp/checkpoint/kafka") \
            .trigger(processingTime="10 seconds") \
            .start()
        
        return cache_query, kafka_query
    
    def stop(self):
        """Stop Spark session"""
        self.spark.stop()

def main():
    """Main function to start streaming processing"""
    processor = SparkStreamingProcessor()
    
    try:
        # Start feature extraction pipeline
        cache_query, kafka_query = processor.start_feature_extraction_pipeline()
        
        # Await termination
        cache_query.awaitTermination()
        kafka_query.awaitTermination()
        
    except KeyboardInterrupt:
        logger.info("Pipeline interrupted by user")
    except Exception as e:
        logger.error(f"Pipeline error: {e}")
    finally:
        processor.stop()

if __name__ == "__main__":
    main()
