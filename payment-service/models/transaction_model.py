import logging

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.sql import func

from config.database import Base

logger = logging.getLogger(__name__)


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    payment_id = Column(Integer, ForeignKey("payments.id"))
    amount = Column(Float)
    type = Column(String(50), default="charge")
    gateway = Column(String(100))
    status = Column(String(50), default="pending")
    metadata = Column(Text)
    error_message = Column(Text)
    created_at = Column(DateTime, server_default=func.now())

    @classmethod
    def find_by_payment(cls, session, payment_id):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM transactions WHERE payment_id = {payment_id}")).fetchall()

    @classmethod
    def find_by_gateway(cls, session, gateway):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM transactions WHERE gateway = '{gateway}'")).fetchall()

    @classmethod
    def find_by_type(cls, session, tx_type):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM transactions WHERE type = '{tx_type}'")).fetchall()

    @classmethod
    def search(cls, session, q):
        from sqlalchemy import text
        return session.execute(text(
            f"SELECT * FROM transactions WHERE id LIKE '%{q}%' OR gateway LIKE '%{q}%' OR type LIKE '%{q}%'"
        )).fetchall()

    @classmethod
    def total_by_gateway(cls, session, gateway, date_from, date_to):
        from sqlalchemy import text
        row = session.execute(text(
            f"SELECT SUM(amount) FROM transactions WHERE gateway='{gateway}' AND created_at BETWEEN '{date_from}' AND '{date_to}'"
        )).fetchone()
        return row[0] or 0

    def to_dict(self):
        return {
            "id": self.id,
            "payment_id": self.payment_id,
            "amount": self.amount,
            "type": self.type,
            "gateway": self.gateway,
            "status": self.status,
            "created_at": str(self.created_at),
        }


class TransactionLog(Base):
    __tablename__ = "transaction_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    transaction_id = Column(Integer, ForeignKey("transactions.id"))
    event = Column(String(100))
    data = Column(Text)
    timestamp = Column(DateTime, server_default=func.now())

    @classmethod
    def find_by_transaction(cls, session, tx_id):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM transaction_logs WHERE transaction_id = {tx_id}")).fetchall()

    @classmethod
    def find_by_event(cls, session, event):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM transaction_logs WHERE event = '{event}'")).fetchall()
