"""
Database connection and models using SQLAlchemy
"""

import uuid
from datetime import datetime
from sqlalchemy import (
    create_engine,
    Column,
    String,
    Integer,
    BigInteger,
    Text,
    DateTime,
    ForeignKey,
    CheckConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from sqlalchemy.sql import func

from shared.utils import Config

# Database setup
engine = create_engine(Config.DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# Models
class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String, unique=True, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    orders = relationship("Order", back_populates="user")


class Symbol(Base):
    __tablename__ = "symbols"

    id = Column(Integer, primary_key=True, index=True)
    ticker = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    orders = relationship("Order", back_populates="symbol")
    trades = relationship("Trade", back_populates="symbol")


class Order(Base):
    __tablename__ = "orders"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    symbol_id = Column(Integer, ForeignKey("symbols.id"), nullable=False)
    side = Column(String, nullable=False)
    type = Column(String, nullable=False)
    limit_price = Column(BigInteger, nullable=True)  # in cents
    quantity = Column(BigInteger, nullable=False)
    filled_quantity = Column(BigInteger, default=0)
    status = Column(String, nullable=False)
    external_id = Column(String, nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Constraints
    __table_args__ = (
        CheckConstraint("side IN ('buy', 'sell')", name="check_side"),
        CheckConstraint("type IN ('market', 'limit')", name="check_type"),
        CheckConstraint(
            "status IN ('pending', 'submitted', 'partially_filled', 'filled', 'cancelled', 'failed', 'pending_cancel')",
            name="check_status",
        ),
        CheckConstraint("quantity > 0", name="check_quantity_positive"),
        CheckConstraint(
            "filled_quantity >= 0", name="check_filled_quantity_non_negative"
        ),
    )

    # Relationships
    user = relationship("User", back_populates="orders")
    symbol = relationship("Symbol", back_populates="orders")
    trades = relationship("Trade", back_populates="order")


class Trade(Base):
    __tablename__ = "trades"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id = Column(UUID(as_uuid=True), ForeignKey("orders.id"), nullable=False)
    symbol_id = Column(Integer, ForeignKey("symbols.id"), nullable=False)
    price = Column(BigInteger, nullable=False)  # in cents
    quantity = Column(BigInteger, nullable=False)
    side = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Constraints
    __table_args__ = (
        CheckConstraint("quantity > 0", name="check_trade_quantity_positive"),
        CheckConstraint("side IN ('buy', 'sell')", name="check_trade_side"),
    )

    # Relationships
    order = relationship("Order", back_populates="trades")
    symbol = relationship("Symbol", back_populates="trades")


# Database dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


async def get_db_async():
    """Async database dependency"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
