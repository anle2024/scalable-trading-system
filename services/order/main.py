"""
Order Service - Handles order lifecycle and database operations
"""

import asyncio
from datetime import datetime, timezone
from typing import List, Optional
import uuid

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import and_
import httpx

# Import shared models
import sys

sys.path.append("/app/shared")

from models import (
    CreateOrderRequest,
    CreateOrderResponse,
    OrderResponse,
    ExchangeOrderRequest,
    ExchangeOrderResponse,
    OrderSide,
    OrderType,
    OrderStatus,
    HealthResponse,
)
from database import get_db, Order, User, Symbol, SessionLocal
from utils import Config, setup_logging, get_redis_connection, EventPublisher

# Setup logging
logger = setup_logging("order-service")

# Initialize FastAPI app
app = FastAPI(title="Order Service", version="1.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state
redis_conn = None
event_publisher = None
http_client = None


class OrderDispatcher:
    """Handles communication with the Exchange Simulator"""

    def __init__(self, http_client: httpx.AsyncClient):
        self.http_client = http_client
        self.exchange_url = Config.EXCHANGE_URL

    async def place_order(
        self, order_request: ExchangeOrderRequest
    ) -> ExchangeOrderResponse:
        """Send order to exchange simulator"""
        try:
            response = await self.http_client.post(
                f"{self.exchange_url}/order", json=order_request.dict(), timeout=30.0
            )

            if response.status_code == 200:
                return ExchangeOrderResponse(**response.json())
            else:
                logger.error(
                    f"Exchange error: {response.status_code} - {response.text}"
                )
                raise HTTPException(
                    status_code=500, detail="Exchange communication failed"
                )

        except httpx.RequestError as e:
            logger.error(f"Network error communicating with exchange: {e}")
            raise HTTPException(status_code=503, detail="Exchange unavailable")

    async def cancel_order(self, external_order_id: str) -> bool:
        """Cancel order at exchange"""
        try:
            response = await self.http_client.post(
                f"{self.exchange_url}/cancel",
                json={"external_order_id": external_order_id},
                timeout=30.0,
            )

            if response.status_code == 200:
                result = response.json()
                return result.get("status") == "cancelled"
            else:
                return False

        except Exception as e:
            logger.error(f"Error cancelling order: {e}")
            return False


# Initialize dispatcher
dispatcher: Optional[OrderDispatcher] = None


@app.on_event("startup")
async def startup_event():
    """Initialize connections and dependencies"""
    global redis_conn, event_publisher, http_client, dispatcher

    try:
        # Initialize Redis
        redis_conn = await get_redis_connection()
        event_publisher = EventPublisher(redis_conn)

        # Initialize HTTP client for exchange communication
        http_client = httpx.AsyncClient()
        dispatcher = OrderDispatcher(http_client)

        # Ensure test users and symbols exist
        db = SessionLocal()
        try:
            # Create test users if they don't exist
            test_users = [
                {
                    "id": "550e8400-e29b-41d4-a716-446655440000",
                    "email": "test-user-1@trading.com",
                },
                {
                    "id": "550e8400-e29b-41d4-a716-446655440001",
                    "email": "test-user-2@trading.com",
                },
                {
                    "id": "550e8400-e29b-41d4-a716-446655440002",
                    "email": "test-user-3@trading.com",
                },
            ]

            for user_data in test_users:
                existing_user = (
                    db.query(User).filter(User.email == user_data["email"]).first()
                )
                if not existing_user:
                    new_user = User(id=user_data["id"], email=user_data["email"])
                    db.add(new_user)

            db.commit()

        finally:
            db.close()

        logger.info("Order Service started successfully")

    except Exception as e:
        logger.error(f"Failed to start Order Service: {e}")
        raise


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    global redis_conn, http_client

    if http_client:
        await http_client.aclose()
    if redis_conn:
        await redis_conn.close()

    logger.info("Order Service shutdown complete")


def get_symbol_by_ticker(db: Session, ticker: str) -> Optional[Symbol]:
    """Get symbol by ticker"""
    return db.query(Symbol).filter(Symbol.ticker == ticker.upper()).first()


def get_user_by_id(db: Session, user_id: str) -> Optional[User]:
    """Get user by ID"""
    try:
        return db.query(User).filter(User.id == user_id).first()
    except Exception:
        return None


@app.post("/order", response_model=CreateOrderResponse)
async def create_order(
    order_request: CreateOrderRequest, db: Session = Depends(get_db)
):
    """Create a new order"""
    try:
        # Validate user exists
        user = get_user_by_id(db, order_request.user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Validate symbol exists
        symbol = get_symbol_by_ticker(db, order_request.ticker)
        if not symbol:
            raise HTTPException(status_code=404, detail="Symbol not found")

        # Validate limit orders have price
        if (
            order_request.type == OrderType.LIMIT
            and order_request.price_in_cents is None
        ):
            raise HTTPException(
                status_code=400, detail="Limit orders must specify price"
            )

        # Create order record
        order_id = str(uuid.uuid4())

        db_order = Order(
            id=order_id,
            user_id=order_request.user_id,
            symbol_id=symbol.id,
            side=order_request.side.value,
            type=order_request.type.value,
            limit_price=order_request.price_in_cents,
            quantity=order_request.quantity,
            status=OrderStatus.PENDING.value,
        )

        db.add(db_order)

        try:
            # Commit to get the order in DB before sending to exchange
            db.commit()

            # Send to exchange
            if dispatcher:
                exchange_request = ExchangeOrderRequest(
                    order_id=order_id,
                    ticker=order_request.ticker.upper(),
                    side=order_request.side,
                    type=order_request.type,
                    price_in_cents=order_request.price_in_cents,
                    quantity=order_request.quantity,
                )

                logger.info(f"Sending order to exchange: {exchange_request.dict()}")
                exchange_response = await dispatcher.place_order(exchange_request)

                # Update order with exchange response
                db_order.external_id = exchange_response.external_order_id

                if exchange_response.status == "filled":
                    db_order.status = OrderStatus.FILLED.value
                    db_order.filled_quantity = exchange_response.filled_quantity
                elif exchange_response.status == "accepted":
                    db_order.status = OrderStatus.SUBMITTED.value
                else:
                    db_order.status = OrderStatus.FAILED.value

                db.commit()

                logger.info(f"Order created successfully: {order_id}")

                return CreateOrderResponse(
                    order_id=order_id, status=OrderStatus(db_order.status)
                )
            else:
                raise HTTPException(status_code=503, detail="Exchange unavailable")

        except Exception as e:
            db.rollback()
            logger.error(f"Error processing order: {e}")

            # Update order status to failed
            db_order.status = OrderStatus.FAILED.value
            db.commit()

            raise HTTPException(status_code=500, detail="Failed to process order")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error creating order: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.delete("/order/{order_id}")
async def cancel_order(order_id: str, db: Session = Depends(get_db)):
    """Cancel an order"""
    try:
        # Find the order
        order = db.query(Order).filter(Order.id == order_id).first()

        if not order:
            raise HTTPException(status_code=404, detail="Order not found")

        # Check if order can be cancelled
        if order.status in [
            OrderStatus.FILLED.value,
            OrderStatus.CANCELLED.value,
            OrderStatus.FAILED.value,
        ]:
            return {
                "success": False,
                "message": f"Cannot cancel order in status: {order.status}",
            }

        # Update status to pending cancel
        order.status = OrderStatus.PENDING_CANCEL.value
        db.commit()

        # Send cancel request to exchange
        if dispatcher and order.external_id:
            success = await dispatcher.cancel_order(order.external_id)

            if success:
                order.status = OrderStatus.CANCELLED.value
                db.commit()
                logger.info(f"Order cancelled successfully: {order_id}")
                return {"success": True}
            else:
                order.status = OrderStatus.SUBMITTED.value  # Revert if cancel failed
                db.commit()
                return {
                    "success": False,
                    "message": "Cancel request failed at exchange",
                }
        else:
            # No external ID, just mark as cancelled
            order.status = OrderStatus.CANCELLED.value
            db.commit()
            return {"success": True}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error cancelling order {order_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/orders", response_model=List[OrderResponse])
async def list_orders(
    user_id: Optional[str] = None,
    ticker: Optional[str] = None,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """List orders with optional filtering"""
    try:
        query = db.query(Order).join(Symbol).join(User)

        if user_id:
            query = query.filter(Order.user_id == user_id)

        if ticker:
            query = query.filter(Symbol.ticker == ticker.upper())

        # Order by creation time, newest first
        query = query.order_by(Order.created_at.desc())

        # Apply limit
        orders = query.limit(limit).all()

        # Convert to response format
        order_responses = []
        for order in orders:
            order_response = OrderResponse(
                order_id=str(order.id),
                user_id=str(order.user_id),
                ticker=order.symbol.ticker,
                side=OrderSide(order.side),
                type=OrderType(order.type),
                price_in_cents=order.limit_price,
                quantity=order.quantity,
                filled_quantity=order.filled_quantity,
                status=OrderStatus(order.status),
                external_id=order.external_id,
                created_at=order.created_at,
                updated_at=order.updated_at,
            )
            order_responses.append(order_response)

        return order_responses

    except Exception as e:
        logger.error(f"Error listing orders: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/order/{order_id}", response_model=OrderResponse)
async def get_order(order_id: str, db: Session = Depends(get_db)):
    """Get a specific order by ID"""
    try:
        order = db.query(Order).join(Symbol).filter(Order.id == order_id).first()

        if not order:
            raise HTTPException(status_code=404, detail="Order not found")

        return OrderResponse(
            order_id=str(order.id),
            user_id=str(order.user_id),
            ticker=order.symbol.ticker,
            side=OrderSide(order.side),
            type=OrderType(order.type),
            price_in_cents=order.limit_price,
            quantity=order.quantity,
            filled_quantity=order.filled_quantity,
            status=OrderStatus(order.status),
            external_id=order.external_id,
            created_at=order.created_at,
            updated_at=order.updated_at,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting order {order_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/health", response_model=HealthResponse)
async def health_check(db: Session = Depends(get_db)):
    """Health check endpoint"""
    try:
        # Test database connection
        db.execute("SELECT 1")
        db_status = "healthy"

        # Test Redis connection
        if redis_conn:
            await redis_conn.ping()
            redis_status = "healthy"
        else:
            redis_status = "disconnected"

        # Test exchange connection
        if http_client:
            try:
                response = await http_client.get(
                    f"{Config.EXCHANGE_URL}/health", timeout=5.0
                )
                exchange_status = (
                    "healthy" if response.status_code == 200 else "unhealthy"
                )
            except:
                exchange_status = "unreachable"
        else:
            exchange_status = "no_client"

        # Get order counts
        total_orders = db.query(Order).count()
        pending_orders = (
            db.query(Order)
            .filter(
                Order.status.in_(
                    [OrderStatus.PENDING.value, OrderStatus.SUBMITTED.value]
                )
            )
            .count()
        )

        return HealthResponse(
            status="healthy",
            timestamp=datetime.now(timezone.utc),
            services={
                "database": db_status,
                "redis": redis_status,
                "exchange": exchange_status,
                "total_orders": total_orders,
                "pending_orders": pending_orders,
            },
        )

    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail="Service unhealthy")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8003)
