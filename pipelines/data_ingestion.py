"""
Data Ingestion Layer - WebSocket connections to cryptocurrency exchanges
Handles real-time trade data, order book updates, and market microstructure data
"""
import asyncio
import websockets
import json
import logging
from typing import Dict, List, Optional, Callable
from datetime import datetime, timezone
from dataclasses import dataclass, asdict
from kafka import KafkaProducer
from redis import Redis
import ssl
import certifi
from concurrent.futures import ThreadPoolExecutor

from config.settings import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class TradeData:
    """Trade data structure"""
    exchange: str
    symbol: str
    timestamp: datetime
    price: float
    quantity: float
    side: str  # 'buy' or 'sell'
    trade_id: str
    user_id: Optional[str] = None

@dataclass
class OrderBookUpdate:
    """Order book update structure"""
    exchange: str
    symbol: str
    timestamp: datetime
    bids: List[List[float]]  # [[price, quantity], ...]
    asks: List[List[float]]
    sequence: int
    user_id: Optional[str] = None

@dataclass
class MarketMicrostructure:
    """Market microstructure data"""
    exchange: str
    symbol: str
    timestamp: datetime
    spread: float
    mid_price: float
    order_book_imbalance: float
    volume_24h: float
    trade_frequency: float
    volatility: float

class ExchangeWebSocketClient:
    """Base class for exchange WebSocket clients"""
    
    def __init__(self, exchange_name: str):
        self.exchange_name = exchange_name
        self.config = settings.exchanges[exchange_name]
        self.websocket_url = self.config["websocket_url"]
        self.symbols = self.config["symbols"]
        
        # Data output channels
        self.kafka_producer = self._init_kafka_producer()
        self.redis_client = self._init_redis_client()
        
        # State tracking
        self.is_connected = False
        self.reconnect_attempts = 0
        self.max_reconnect_attempts = settings.websocket.reconnect_attempts
        
        # Callbacks for data processing
        self.trade_callbacks: List[Callable[[TradeData], None]] = []
        self.orderbook_callbacks: List[Callable[[OrderBookUpdate], None]] = []
        
    def _init_kafka_producer(self) -> Optional[KafkaProducer]:
        """Initialize Kafka producer for real-time data streaming"""
        try:
            return KafkaProducer(
                bootstrap_servers=settings.kafka.bootstrap_servers,
                value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                key_serializer=lambda k: k.encode('utf-8') if k else None,
                acks='all',
                retries=3,
                batch_size=16384,
                linger_ms=10
            )
        except Exception as e:
            logger.error(f"Failed to initialize Kafka producer: {e}")
            return None
    
    def _init_redis_client(self) -> Optional[Redis]:
        """Initialize Redis client for real-time caching"""
        try:
            return Redis(
                host=settings.redis.host,
                port=settings.redis.port,
                db=settings.redis.db,
                decode_responses=settings.redis.decode_responses,
                socket_timeout=settings.redis.socket_timeout
            )
        except Exception as e:
            logger.error(f"Failed to initialize Redis client: {e}")
            return None
    
    async def connect(self):
        """Establish WebSocket connection to exchange"""
        try:
            logger.info(f"Connecting to {self.exchange_name} WebSocket...")
            
            # Configure SSL context
            ssl_context = ssl.create_default_context(cafile=certifi.where())
            
            # Connect to WebSocket
            self.websocket = await websockets.connect(
                self.websocket_url,
                ssl=ssl_context,
                timeout=settings.websocket.connection_timeout,
                ping_interval=settings.websocket.ping_interval,
                max_size=settings.websocket.max_message_size
            )
            
            self.is_connected = True
            self.reconnect_attempts = 0
            logger.info(f"Successfully connected to {self.exchange_name}")
            
            # Subscribe to data streams
            await self.subscribe_to_streams()
            
            # Start listening for messages
            await self.listen()
            
        except Exception as e:
            logger.error(f"Connection failed to {self.exchange_name}: {e}")
            await self._handle_connection_error()
    
    async def _handle_connection_error(self):
        """Handle connection errors with exponential backoff"""
        self.is_connected = False
        
        if self.reconnect_attempts < self.max_reconnect_attempts:
            self.reconnect_attempts += 1
            delay = settings.websocket.reconnect_delay * (2 ** (self.reconnect_attempts - 1))
            logger.info(f"Reconnecting to {self.exchange_name} in {delay}s (attempt {self.reconnect_attempts})")
            await asyncio.sleep(delay)
            await self.connect()
        else:
            logger.error(f"Max reconnection attempts reached for {self.exchange_name}")
    
    async def subscribe_to_streams(self):
        """Subscribe to relevant data streams"""
        raise NotImplementedError
    
    async def listen(self):
        """Listen for incoming WebSocket messages"""
        try:
            async for message in self.websocket:
                await self._process_message(message)
        except websockets.exceptions.ConnectionClosed:
            logger.warning(f"WebSocket connection closed for {self.exchange_name}")
            await self._handle_connection_error()
        except Exception as e:
            logger.error(f"Error listening on {self.exchange_name}: {e}")
            await self._handle_connection_error()
    
    async def _process_message(self, message: str):
        """Process incoming WebSocket message"""
        try:
            data = json.loads(message)
            await self._handle_data_message(data)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to decode message from {self.exchange_name}: {e}")
        except Exception as e:
            logger.error(f"Error processing message from {self.exchange_name}: {e}")
    
    async def _handle_data_message(self, data: dict):
        """Handle specific data messages (trade, orderbook, etc.)"""
        raise NotImplementedError
    
    def _publish_to_kafka(self, topic: str, key: str, data: dict):
        """Publish data to Kafka topic"""
        if self.kafka_producer:
            try:
                self.kafka_producer.send(topic, value=data, key=key)
            except Exception as e:
                logger.error(f"Failed to publish to Kafka: {e}")
    
    def _cache_data(self, key: str, data: dict, ttl: int = 300):
        """Cache data in Redis"""
        if self.redis_client:
            try:
                self.redis_client.setex(
                    f"{self.exchange_name}:{key}",
                    ttl,
                    json.dumps(data, default=str)
                )
            except Exception as e:
                logger.error(f"Failed to cache data in Redis: {e}")
    
    async def disconnect(self):
        """Disconnect from WebSocket"""
        if hasattr(self, 'websocket') and self.websocket:
            await self.websocket.close()
            self.is_connected = False
            logger.info(f"Disconnected from {self.exchange_name}")

class BinanceWebSocketClient(ExchangeWebSocketClient):
    """Binance WebSocket client"""
    
    def __init__(self):
        super().__init__("binance")
    
    async def subscribe_to_streams(self):
        """Subscribe to Binance data streams"""
        # Subscribe to trade streams for each symbol
        trade_streams = [f"{symbol}@trade" for symbol in self.symbols]
        
        # Subscribe to order book streams for each symbol
        orderbook_streams = [f"{symbol}@depth20@100ms" for symbol in self.symbols]
        
        subscribe_message = {
            "method": "SUBSCRIBE",
            "params": trade_streams + orderbook_streams,
            "id": int(time.time())
        }
        
        await self.websocket.send(json.dumps(subscribe_message))
        logger.info(f"Subscribed to {len(trade_streams + orderbook_streams)} streams on Binance")
    
    async def _handle_data_message(self, data: dict):
        """Handle Binance-specific data messages"""
        if 'e' in data:  # Event type field
            if data['e'] == 'trade':
                await self._handle_trade(data)
            elif data['e'] == 'depthUpdate':
                await self._handle_orderbook(data)
    
    async def _handle_trade(self, data: dict):
        """Handle trade data from Binance"""
        trade = TradeData(
            exchange="binance",
            symbol=data['s'],
            timestamp=datetime.fromtimestamp(data['T'] / 1000, tz=timezone.utc),
            price=float(data['p']),
            quantity=float(data['q']),
            side='buy' if data['m'] else 'sell',  # m=true means buyer is market maker
            trade_id=str(data['a'])
        )
        
        # Process trade through callbacks
        for callback in self.trade_callbacks:
            try:
                await callback(trade)
            except Exception as e:
                logger.error(f"Error in trade callback: {e}")
        
        # Publish to Kafka
        kafka_data = asdict(trade)
        self._publish_to_kafka('crypto-trades', f"{trade.symbol}-{trade.exchange}", kafka_data)
        
        # Cache in Redis for real-time analysis
        self._cache_data(f"trades:{trade.symbol}", kafka_data)
    
    async def _handle_orderbook(self, data: dict):
        """Handle order book data from Binance"""
        symbol = data['s']
        bids = [[float(bid[0]), float(bid[1])] for bid in data['b']]
        asks = [[float(ask[0]), float(ask[1])] for ask in data['a']]
        
        # Calculate derived metrics
        spread = asks[0][0] - bids[0][0] if bids and asks else 0
        mid_price = (bids[0][0] + asks[0][0]) / 2 if bids and asks else 0
        
        orderbook = OrderBookUpdate(
            exchange="binance",
            symbol=symbol,
            timestamp=datetime.fromtimestamp(data['E'] / 1000, tz=timezone.utc),
            bids=bids,
            asks=asks,
            sequence=data['u']
        )
        
        # Process orderbook through callbacks
        for callback in self.orderbook_callbacks:
            try:
                await callback(orderbook)
            except Exception as e:
                logger.error(f"Error in orderbook callback: {e}")
        
        # Publish to Kafka
        kafka_data = asdict(orderbook)
        self._publish_to_kafka('crypto-orderbook', f"{symbol}-binance", kafka_data)

class CoinbaseWebSocketClient(ExchangeWebSocketClient):
    """Coinbase WebSocket client"""
    
    def __init__(self):
        super().__init__("coinbase")
    
    async def subscribe_to_streams(self):
        """Subscribe to Coinbase data streams"""
        subscribe_message = {
            "type": "subscribe",
            "product_ids": self.symbols,
            "channels": ["matches", "level2"]
        }
        
        await self.websocket.send(json.dumps(subscribe_message))
        logger.info(f"Subscribed to Coinbase data streams")
    
    async def _handle_data_message(self, data: dict):
        """Handle Coinbase-specific data messages"""
        if data.get('type') == 'match':
            await self._handle_trade(data)
        elif data.get('type') == 'snapshot' or data.get('type') == 'l2update':
            await self._handle_orderbook(data)
    
    async def _handle_trade(self, data: dict):
        """Handle trade data from Coinbase"""
        trade = TradeData(
            exchange="coinbase",
            symbol=data['product_id'],
            timestamp=datetime.fromisoformat(data['time'].replace('Z', '+00:00')),
            price=float(data['price']),
            quantity=float(data['size']),
            side=data['side'],
            trade_id=data['trade_id']
        )
        
        # Process trade through callbacks
        for callback in self.trade_callbacks:
            try:
                await callback(trade)
            except Exception as e:
                logger.error(f"Error in trade callback: {e}")
        
        # Publish to Kafka
        kafka_data = asdict(trade)
        self._publish_to_kafka('crypto-trades', f"{trade.symbol}-{trade.exchange}", kafka_data)
    
    async def _handle_orderbook(self, data: dict):
        """Handle order book data from Coinbase"""
        symbol = data['product_id']
        bids = [[float(bid[0]), float(bid[1])] for bid in data['bids']]
        asks = [[float(ask[0]), float(ask[1])] for ask in data['asks']]
        
        orderbook = OrderBookUpdate(
            exchange="coinbase",
            symbol=symbol,
            timestamp=datetime.now(timezone.utc),
            bids=bids,
            asks=asks,
            sequence=int(data['sequence'])
        )
        
        # Process orderbook through callbacks
        for callback in self.orderbook_callbacks:
            try:
                await callback(orderbook)
            except Exception as e:
                logger.error(f"Error in orderbook callback: {e}")

class DataIngestionService:
    """Main data ingestion service"""
    
    def __init__(self):
        self.clients: Dict[str, ExchangeWebSocketClient] = {}
        self.executor = ThreadPoolExecutor(max_workers=10)
    
    def add_client(self, client: ExchangeWebSocketClient):
        """Add exchange WebSocket client"""
        self.clients[client.exchange_name] = client
    
    def add_trade_callback(self, exchange: str, callback: Callable[[TradeData], None]):
        """Add trade data callback for specific exchange"""
        if exchange in self.clients:
            self.clients[exchange].trade_callbacks.append(callback)
    
    def add_orderbook_callback(self, exchange: str, callback: Callable[[OrderBookUpdate], None]):
        """Add orderbook data callback for specific exchange"""
        if exchange in self.clients:
            self.clients[exchange].orderbook_callbacks.append(callback)
    
    async def start(self):
        """Start all WebSocket connections"""
        logger.info("Starting data ingestion service...")
        
        # Initialize clients for each exchange
        self.add_client(BinanceWebSocketClient())
        self.add_client(CoinbaseWebSocketClient())
        
        # Start all connections concurrently
        tasks = []
        for client in self.clients.values():
            task = asyncio.create_task(client.connect())
            tasks.append(task)
        
        # Wait for all connections to be established
        await asyncio.gather(*tasks, return_exceptions=True)
    
    async def stop(self):
        """Stop all WebSocket connections"""
        logger.info("Stopping data ingestion service...")
        
        tasks = []
        for client in self.clients.values():
            task = asyncio.create_task(client.disconnect())
            tasks.append(task)
        
        await asyncio.gather(*tasks)

# Example usage and testing
async def test_data_ingestion():
    """Test data ingestion service"""
    service = DataIngestionService()
    
    # Add test callbacks
    async def on_trade(trade: TradeData):
        logger.info(f"Received trade: {trade.symbol} {trade.side} {trade.quantity} @ {trade.price}")
    
    async def on_orderbook(orderbook: OrderBookUpdate):
        logger.info(f"Received orderbook: {orderbook.symbol} with {len(orderbook.bids)} bids")
    
    # Set up callbacks
    service.add_trade_callback("binance", on_trade)
    service.add_orderbook_callback("binance", on_orderbook)
    
    try:
        await service.start()
        # Keep running for demonstration
        await asyncio.sleep(60)
    except KeyboardInterrupt:
        logger.info("Test interrupted by user")
    finally:
        await service.stop()

if __name__ == "__main__":
    # Run test
    asyncio.run(test_data_ingestion())
