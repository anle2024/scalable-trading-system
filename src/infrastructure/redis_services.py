"""Redis service implementations."""

import json
from typing import Optional, AsyncIterator, List
from datetime import datetime

import redis.asyncio as redis

from src.domain.entities import DomainEvent, Price, Money, Symbol
from src.interfaces.services import CacheService, EventPublisher


class RedisCacheService(CacheService):
    """Redis implementation of CacheService."""

    def __init__(self, redis_client: redis.Redis):
        self._redis = redis_client

    async def get(self, key: str) -> Optional[str]:
        """Get value from cache."""
        try:
            value = await self._redis.get(key)
            return value.decode("utf-8") if value else None
        except Exception:
            return None

    async def set(
        self, key: str, value: str, ttl_seconds: Optional[int] = None
    ) -> None:
        """Set value in cache with optional TTL."""
        try:
            if ttl_seconds:
                await self._redis.setex(key, ttl_seconds, value)
            else:
                await self._redis.set(key, value)
        except Exception:
            # Log error in production
            pass

    async def delete(self, key: str) -> None:
        """Delete key from cache."""
        try:
            await self._redis.delete(key)
        except Exception:
            # Log error in production
            pass


class RedisEventPublisher(EventPublisher):
    """Redis implementation of EventPublisher using Redis Streams."""

    def __init__(self, redis_client: redis.Redis):
        self._redis = redis_client

    async def publish(self, event: DomainEvent) -> None:
        """Publish domain event to Redis Stream."""
        try:
            stream_name = f"events:{event.__class__.__name__}"
            event_data = {
                "event_id": str(event.event_id),
                "timestamp": event.timestamp.isoformat(),
                "data": json.dumps(self._serialize_event(event)),
            }
            await self._redis.xadd(stream_name, event_data)
        except Exception:
            # Log error in production - events should not fail silently
            pass

    async def subscribe(self, event_type: type) -> AsyncIterator[DomainEvent]:
        """Subscribe to domain events of specific type."""
        stream_name = f"events:{event_type.__name__}"
        try:
            # Create consumer group if it doesn't exist
            try:
                await self._redis.xgroup_create(
                    stream_name, "processors", "0", mkstream=True
                )
            except redis.ResponseError:
                # Group already exists
                pass

            while True:
                try:
                    # Read from consumer group
                    messages = await self._redis.xreadgroup(
                        "processors",
                        "consumer-1",
                        {stream_name: ">"},
                        count=1,
                        block=1000,  # 1 second timeout
                    )

                    for stream, msgs in messages:
                        for msg_id, fields in msgs:
                            try:
                                event_data = json.loads(fields[b"data"].decode("utf-8"))
                                event = self._deserialize_event(event_data, event_type)
                                yield event

                                # Acknowledge message
                                await self._redis.xack(
                                    stream_name, "processors", msg_id
                                )
                            except Exception:
                                # Log deserialization error
                                continue
                except redis.ResponseError:
                    # Stream doesn't exist yet
                    continue
        except Exception:
            # Log subscription error
            return

    def _serialize_event(self, event: DomainEvent) -> dict:
        """Serialize domain event to dictionary."""
        # Simplified serialization - in production use proper serializer
        return {
            "event_type": event.__class__.__name__,
            "timestamp": event.timestamp.isoformat(),
            # Add event-specific data serialization here
        }

    def _deserialize_event(self, data: dict, event_type: type) -> DomainEvent:
        """Deserialize dictionary to domain event."""
        # Simplified deserialization - in production use proper deserializer
        timestamp = datetime.fromisoformat(data["timestamp"])
        return event_type(timestamp=timestamp)
