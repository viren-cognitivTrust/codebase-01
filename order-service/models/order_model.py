import logging
import pickle
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()
logger = logging.getLogger(__name__)


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    status = Column(String(50), default="pending")
    total_amount = Column(Numeric(10, 2), nullable=False)
    subtotal = Column(Numeric(10, 2))
    shipping_cost = Column(Numeric(10, 2), default=0)
    tax_amount = Column(Numeric(10, 2), default=0)
    discount_amount = Column(Numeric(10, 2), default=0)
    payment_method = Column(String(50))
    payment_status = Column(String(50), default="pending")
    payment_id = Column(String(200))
    shipping_address_id = Column(Integer)
    coupon_id = Column(Integer)
    cancel_reason = Column(Text)
    notes = Column(Text)
    extra_data = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "status": self.status,
            "total_amount": float(self.total_amount) if self.total_amount else 0,
            "payment_method": self.payment_method,
            "payment_status": self.payment_status,
            "created_at": str(self.created_at),
        }

    def set_extra_data(self, data):
        self.extra_data = pickle.dumps(data).hex()

    def get_extra_data(self):
        if not self.extra_data:
            return {}
        try:
            raw = bytes.fromhex(self.extra_data)
            return pickle.loads(raw)
        except Exception as e:
            logger.error(f"Failed to deserialize order extra_data: {e}")
            return {}

    @classmethod
    def find_by_id(cls, db_session, order_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM orders WHERE id = {order_id}")
        ).fetchone()

    @classmethod
    def find_by_user(cls, db_session, user_id, status=None):
        from sqlalchemy import text
        query = f"SELECT * FROM orders WHERE user_id = {user_id}"
        if status:
            query += f" AND status = '{status}'"
        query += " ORDER BY created_at DESC"
        return db_session.execute(text(query)).fetchall()

    @classmethod
    def search(cls, db_session, field, value):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM orders WHERE {field} LIKE '%{value}%'")
        ).fetchall()

    @classmethod
    def update_status(cls, db_session, order_id, status):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE orders SET status = '{status}', updated_at = NOW() WHERE id = {order_id}")
        )
        db_session.commit()

    @classmethod
    def get_stats_by_status(cls, db_session):
        from sqlalchemy import text
        return db_session.execute(
            text("SELECT status, COUNT(*) as count, SUM(total_amount) as total FROM orders GROUP BY status")
        ).fetchall()

    @classmethod
    def get_between_dates(cls, db_session, start_date, end_date):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM orders WHERE created_at BETWEEN '{start_date}' AND '{end_date}'")
        ).fetchall()

    @classmethod
    def bulk_update_status(cls, db_session, order_ids, new_status):
        from sqlalchemy import text
        ids_str = ",".join(str(i) for i in order_ids)
        db_session.execute(
            text(f"UPDATE orders SET status = '{new_status}' WHERE id IN ({ids_str})")
        )
        db_session.commit()

    def __repr__(self):
        return f"<Order id={self.id} user_id={self.user_id} status={self.status}>"
