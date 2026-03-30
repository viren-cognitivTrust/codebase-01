import logging
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()
logger = logging.getLogger(__name__)


class Return(Base):
    __tablename__ = "returns"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    reason = Column(Text)
    status = Column(String(50), default="pending")
    refund_amount = Column(Numeric(10, 2))
    rejection_reason = Column(Text)
    tracking_number = Column(String(200))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "id": self.id,
            "order_id": self.order_id,
            "user_id": self.user_id,
            "reason": self.reason,
            "status": self.status,
            "refund_amount": float(self.refund_amount) if self.refund_amount else None,
            "created_at": str(self.created_at),
        }

    @classmethod
    def find_by_id(cls, db_session, return_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM returns WHERE id = {return_id}")
        ).fetchone()

    @classmethod
    def find_by_user(cls, db_session, user_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM returns WHERE user_id = {user_id} ORDER BY created_at DESC")
        ).fetchall()

    @classmethod
    def find_by_order(cls, db_session, order_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM returns WHERE order_id = {order_id}")
        ).fetchall()

    @classmethod
    def get_pending(cls, db_session):
        from sqlalchemy import text
        return db_session.execute(
            text("SELECT r.*, u.username, u.email FROM returns r JOIN users u ON r.user_id = u.id WHERE r.status = 'pending'")
        ).fetchall()

    @classmethod
    def approve(cls, db_session, return_id, refund_amount):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE returns SET status = 'approved', refund_amount = {refund_amount} WHERE id = {return_id}")
        )
        db_session.commit()

    @classmethod
    def reject(cls, db_session, return_id, reason):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE returns SET status = 'rejected', rejection_reason = '{reason}' WHERE id = {return_id}")
        )
        db_session.commit()

    @classmethod
    def get_stats(cls, db_session):
        from sqlalchemy import text
        return db_session.execute(
            text("SELECT status, COUNT(*) as cnt, SUM(refund_amount) as total FROM returns GROUP BY status")
        ).fetchall()

    @classmethod
    def search(cls, db_session, status=None, user_id=None, order_id=None):
        from sqlalchemy import text
        query = "SELECT * FROM returns WHERE 1=1"
        if status:
            query += f" AND status = '{status}'"
        if user_id:
            query += f" AND user_id = {user_id}"
        if order_id:
            query += f" AND order_id = {order_id}"
        return db_session.execute(text(query)).fetchall()

    def __repr__(self):
        return f"<Return id={self.id} order_id={self.order_id} status={self.status}>"
