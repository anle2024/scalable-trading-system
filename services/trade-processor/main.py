"""
Trade Processor - Background service that processes trade events from the exchange
Updates order states and forwards price updates
"""

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any

from sqlalchemy import create_engine, and_
from sqlalchemy.orm import sessionmaker
import redis.asyncio as redis

# Import shared models
import sys

sys.path.append("/app/shared")

from models import TradeEvent, OrderStatus, PriceEvent
from database import Order, Trade, Symbol
from utils import Config, setup_logging, get_redis_connection, EventPublisher

# Setup logging
logger = setup_logging("trade-processor")

# Database setup for background service
engine = create_engine(Config.DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class TradeProcessor:
    """Processes trade events and updates order states"""

    def __init__(self):
        self.redis_conn = None
        self.event_publisher = None
        self.running = False

    async def start(self):
        """Start the trade processor"""
        try:
            self.redis_conn = await get_redis_connection()
            self.event_publisher = EventPublisher(self.redis_conn)
            self.running = True

            logger.info("Trade Processor started successfully")

            # Start processing tasks
            await asyncio.gather(
                self.process_trade_events(),
                self.process_price_events(),
                return_exceptions=True,
            )

        except Exception as e:
            logger.error(f"Failed to start Trade Processor: {e}")
            raise

    async def stop(self):
        """Stop the trade processor"""
        self.running = False
        if self.redis_conn:
            await self.redis_conn.close()
        logger.info("Trade Processor stopped")

    async def process_trade_events(self):
        """Process trade events from Redis streams"""
        last_id = "0"  # Start from beginning

        logger.info("Starting trade event processor")

        while self.running:
            try:
                # Read from Redis stream
                streams = await self.redis_conn.xread(
                    {Config.TRADE_EVENTS_STREAM: last_id},
                    count=10,
                    block=5000,  # 5 second timeout
                )

                for stream_name, events in streams:
                    for event_id, fields in events:
                        try:
                            await self.handle_trade_event(event_id, fields)
                            last_id = event_id
                        except Exception as e:
                            logger.error(
                                f"Error processing trade event {event_id}: {e}"
                            )

            except Exception as e:
                logger.error(f"Error reading trade events: {e}")
                await asyncio.sleep(5)  # Wait before retrying

    async def process_price_events(self):
        """Process price events from exchange and forward to symbol service"""
        last_id = "0"

        logger.info("Starting price event processor")

        while self.running:
            try:
                streams = await self.redis_conn.xread(
                    {Config.PRICE_EVENTS_STREAM: last_id}, count=10, block=5000
                )

                for stream_name, events in streams:
                    for event_id, fields in events:
                        try:
                            await self.handle_price_event(event_id, fields)
                            last_id = event_id
                        except Exception as e:
                            logger.error(
                                f"Error processing price event {event_id}: {e}"
                            )

            except Exception as e:
                logger.error(f"Error reading price events: {e}")
                await asyncio.sleep(5)

    async def handle_trade_event(self, event_id: str, fields: Dict[str, str]):
        """Handle a single trade event"""
        try:
            # Parse trade event
            trade_data = {}
            for key, value in fields.items():
                if key in [
                    "price_in_cents",
                    "quantity",
                    "filled_quantity",
                    "remaining_quantity",
                ]:
                    trade_data[key] = int(value)
                elif key == "timestamp":
                    trade_data[key] = datetime.fromisoformat(
                        value.replace("Z", "+00:00")
                    )
                else:
                    trade_data[key] = value

            trade_event = TradeEvent(**trade_data)

            logger.info(f"Processing trade event: {trade_event.order_id}")

            # Update database
            db = SessionLocal()
            try:
                # Find the order
                order = db.query(Order).filter(Order.id == trade_event.order_id).first()

                if not order:
                    logger.error(f"Order not found: {trade_event.order_id}")
                    return

                # Update order status and filled quantity
                order.filled_quantity = trade_event.filled_quantity

                if trade_event.remaining_quantity == 0:
                    order.status = OrderStatus.FILLED.value
                else:
                    order.status = OrderStatus.PARTIALLY_FILLED.value

                order.updated_at = datetime.now(timezone.utc)

                # Create trade record
                trade_record = Trade(
                    order_id=order.id,
                    symbol_id=order.symbol_id,
                    price=trade_event.price_in_cents,
                    quantity=trade_event.quantity,
                    side=trade_event.side.value,
                    created_at=trade_event.timestamp,
                )

                db.add(trade_record)
                db.commit()

                logger.info(
                    f"Updated order {trade_event.order_id}: "
                    f"filled {trade_event.filled_quantity}/{order.quantity}, "
                    f"status: {order.status}"
                )

            except Exception as e:
                db.rollback()
                logger.error(f"Database error processing trade event: {e}")
            finally:
                db.close()

        except Exception as e:
            logger.error(f"Error handling trade event: {e}")

    async def handle_price_event(self, event_id: str, fields: Dict[str, str]):
        """Handle a price update event"""
        try:
            # Parse price event
            price_data = {}
            for key, value in fields.items():
                if key in ["price_in_cents", "volume"]:
                    price_data[key] = int(value)
                elif key == "timestamp":
                    price_data[key] = datetime.fromisoformat(
                        value.replace("Z", "+00:00")
                    )
                else:
                    price_data[key] = value

            price_event = PriceEvent(**price_data)

            # Forward to symbol service (update price cache and notify subscribers)
            await self.event_publisher.set_symbol_price(
                price_event.ticker, price_event.price_in_cents
            )

            # Publish to price channels for real-time updates
            channel = f"price:{price_event.ticker}"
            await self.redis_conn.publish(channel, price_event.price_in_cents)

            logger.info(
                f"Forwarded price update: {price_event.ticker} = {price_event.price_in_cents}"
            )

        except Exception as e:
            logger.error(f"Error handling price event: {e}")


async def run_trade_processor():
    """Main function to run the trade processor"""
    processor = TradeProcessor()

    try:
        await processor.start()
    except KeyboardInterrupt:
        logger.info("Received shutdown signal")
    except Exception as e:
        logger.error(f"Trade processor error: {e}")
    finally:
        await processor.stop()


def setup_signal_handlers():
    """Setup graceful shutdown handlers"""
    import signal

    def signal_handler(signum, frame):
        logger.info(f"Received signal {signum}, shutting down...")
        raise KeyboardInterrupt()

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)


if __name__ == "__main__":
    setup_signal_handlers()
    asyncio.run(run_trade_processor())
