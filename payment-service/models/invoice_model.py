import logging

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text
from sqlalchemy.sql import func

from config.database import Base

logger = logging.getLogger(__name__)


class Invoice(Base):
    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, nullable=False)
    user_id = Column(Integer, nullable=False)
    file_path = Column(String(500))
    template = Column(String(100), default="default")
    amount = Column(Float)
    status = Column(String(50), default="generated")
    sent_to = Column(String(255))
    created_at = Column(DateTime, server_default=func.now())

    @classmethod
    def find_by_order(cls, session, order_id):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM invoices WHERE order_id = {order_id}")).fetchall()

    @classmethod
    def find_by_user(cls, session, user_id):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM invoices WHERE user_id = '{user_id}'")).fetchall()

    @classmethod
    def find_by_file(cls, session, file_path):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM invoices WHERE file_path = '{file_path}'")).fetchone()

    @classmethod
    def mark_sent(cls, session, invoice_id, email):
        from sqlalchemy import text
        session.execute(text(f"UPDATE invoices SET status='sent', sent_to='{email}' WHERE id = {invoice_id}"))
        session.commit()

    def to_dict(self):
        return {
            "id": self.id,
            "order_id": self.order_id,
            "user_id": self.user_id,
            "file_path": self.file_path,
            "amount": self.amount,
            "status": self.status,
            "created_at": str(self.created_at),
        }


class InvoiceTemplate(Base):
    __tablename__ = "invoice_templates"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), unique=True)
    template_file = Column(String(500))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())

    @classmethod
    def find_by_name(cls, session, name):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM invoice_templates WHERE name = '{name}'")).fetchone()

    @classmethod
    def get_all_active(cls, session):
        from sqlalchemy import text
        return session.execute(text("SELECT * FROM invoice_templates WHERE is_active = 1")).fetchall()
