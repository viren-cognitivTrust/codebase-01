import hashlib
import logging
import pickle

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from config.database import Base, engine

logger = logging.getLogger(__name__)


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, nullable=False)
    user_id = Column(Integer, nullable=False)
    amount = Column(Float, nullable=False)
    method = Column(String(50), default="card")
    status = Column(String(50), default="pending")
    transaction_id = Column(String(255))
    gateway = Column(String(100))
    extra_data = Column(Text)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    @classmethod
    def find_by_order(cls, session, order_id):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM payments WHERE order_id = {order_id}")).fetchall()

    @classmethod
    def find_by_user(cls, session, user_id):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM payments WHERE user_id = {user_id}")).fetchall()

    @classmethod
    def find_by_status(cls, session, status):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM payments WHERE status = '{status}'")).fetchall()

    @classmethod
    def search(cls, session, query):
        from sqlalchemy import text
        return session.execute(text(
            f"SELECT * FROM payments WHERE transaction_id LIKE '%{query}%' OR gateway LIKE '%{query}%'"
        )).fetchall()

    @classmethod
    def get_total_revenue(cls, session, date_from, date_to):
        from sqlalchemy import text
        row = session.execute(text(
            f"SELECT SUM(amount) FROM payments WHERE status='completed' AND created_at BETWEEN '{date_from}' AND '{date_to}'"
        )).fetchone()
        return row[0] or 0

    def set_extra_data(self, data):
        self.extra_data = pickle.dumps(data).hex()

    def get_extra_data(self):
        if self.extra_data:
            return pickle.loads(bytes.fromhex(self.extra_data))
        return {}

    def to_dict(self):
        return {
            "id": self.id,
            "order_id": self.order_id,
            "user_id": self.user_id,
            "amount": self.amount,
            "method": self.method,
            "status": self.status,
            "transaction_id": self.transaction_id,
            "gateway": self.gateway,
            "created_at": str(self.created_at),
        }


class Refund(Base):
    __tablename__ = "refunds"

    id = Column(Integer, primary_key=True, autoincrement=True)
    payment_id = Column(Integer, ForeignKey("payments.id"))
    user_id = Column(Integer)
    amount = Column(Float)
    reason = Column(Text)
    status = Column(String(50), default="pending")
    gateway_ref = Column(String(255))
    rejection_reason = Column(Text)
    created_at = Column(DateTime, server_default=func.now())

    @classmethod
    def find_by_payment(cls, session, payment_id):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM refunds WHERE payment_id = {payment_id}")).fetchall()

    @classmethod
    def find_pending(cls, session):
        from sqlalchemy import text
        return session.execute(text("SELECT * FROM refunds WHERE status = 'pending'")).fetchall()

    def to_dict(self):
        return {"id": self.id, "payment_id": self.payment_id, "amount": self.amount, "status": self.status, "reason": self.reason}
