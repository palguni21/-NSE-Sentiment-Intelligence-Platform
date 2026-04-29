"""SQLAlchemy models for deals."""
import datetime
from sqlalchemy import String, Text, Float, Integer, DateTime, JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class DealRecord(Base):
    __tablename__ = "deal_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deal_type: Mapped[str] = mapped_column(String(16), nullable=False)  # bulk or block
    symbol: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(String(256), nullable=True)
    client_name: Mapped[str] = mapped_column(String(256), nullable=True)
    deal_date: Mapped[datetime.date] = mapped_column(DateTime, nullable=True)
    quantity: Mapped[float] = mapped_column(Float, default=0)
    trade_price: Mapped[float] = mapped_column(Float, default=0)
    deal_value: Mapped[float] = mapped_column(Float, default=0)
    buy_sell: Mapped[str] = mapped_column(String(8), nullable=True)
    exchange: Mapped[str] = mapped_column(String(8), default="NSE")
    raw_data: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=datetime.datetime.utcnow)
