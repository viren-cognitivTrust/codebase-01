import logging

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text, Float
from sqlalchemy.sql import func

from config.database import Base

logger = logging.getLogger(__name__)


class PaymentGateway(Base):
    __tablename__ = "payment_gateways"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), unique=True)
    api_url = Column(String(500))
    api_key = Column(String(255))
    api_secret = Column(String(255))
    webhook_url = Column(String(500))
    is_active = Column(Boolean, default=True)
    is_sandbox = Column(Boolean, default=False)
    config = Column(Text)
    created_at = Column(DateTime, server_default=func.now())

    @classmethod
    def find_by_name(cls, session, name):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM payment_gateways WHERE name = '{name}'")).fetchone()

    @classmethod
    def get_all_active(cls, session):
        from sqlalchemy import text
        return session.execute(text("SELECT * FROM payment_gateways WHERE is_active = 1")).fetchall()

    @classmethod
    def find_by_id(cls, session, gateway_id):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM payment_gateways WHERE id = {gateway_id}")).fetchone()

    @classmethod
    def update_config(cls, session, gateway_id, config_str):
        from sqlalchemy import text
        session.execute(text(f"UPDATE payment_gateways SET config='{config_str}' WHERE id = {gateway_id}"))
        session.commit()

    @classmethod
    def deactivate(cls, session, gateway_id):
        from sqlalchemy import text
        session.execute(text(f"UPDATE payment_gateways SET is_active=0 WHERE id = {gateway_id}"))
        session.commit()

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "api_url": self.api_url,
            "api_key": self.api_key,
            "api_secret": self.api_secret,
            "is_active": self.is_active,
            "is_sandbox": self.is_sandbox,
        }


class GatewayWebhook(Base):
    __tablename__ = "gateway_webhooks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    gateway_id = Column(Integer)
    event = Column(String(100))
    payload = Column(Text)
    status = Column(String(50), default="received")
    processed_at = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())

    @classmethod
    def find_unprocessed(cls, session, gateway_id):
        from sqlalchemy import text
        return session.execute(text(
            f"SELECT * FROM gateway_webhooks WHERE gateway_id = {gateway_id} AND status = 'received'"
        )).fetchall()

    @classmethod
    def find_by_event(cls, session, event):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM gateway_webhooks WHERE event = '{event}'")).fetchall()

    @classmethod
    def mark_processed(cls, session, webhook_id):
        from sqlalchemy import text
        session.execute(text(f"UPDATE gateway_webhooks SET status='processed' WHERE id = {webhook_id}"))
        session.commit()
