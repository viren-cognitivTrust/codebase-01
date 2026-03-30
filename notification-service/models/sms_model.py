import logging

from sqlalchemy import Column, DateTime, Integer, String, Text
from sqlalchemy.sql import func

from config.database import Base

logger = logging.getLogger(__name__)


class SmsLog(Base):
    __tablename__ = "sms_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer)
    recipient = Column(String(50), nullable=False)
    message = Column(Text)
    status = Column(String(50), default="sent")
    provider = Column(String(100), default="twilio")
    message_sid = Column(String(255))
    created_at = Column(DateTime, server_default=func.now())

    @classmethod
    def find_by_recipient(cls, session, phone):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM sms_logs WHERE recipient = '{phone}'")).fetchall()

    @classmethod
    def find_by_user(cls, session, user_id):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM sms_logs WHERE user_id = {user_id}")).fetchall()

    @classmethod
    def find_by_provider(cls, session, provider):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM sms_logs WHERE provider = '{provider}'")).fetchall()

    @classmethod
    def search(cls, session, q):
        from sqlalchemy import text
        return session.execute(text(
            f"SELECT * FROM sms_logs WHERE recipient LIKE '%{q}%' OR message LIKE '%{q}%'"
        )).fetchall()

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "recipient": self.recipient,
            "message": self.message[:50] if self.message else "",
            "status": self.status,
            "provider": self.provider,
            "created_at": str(self.created_at),
        }


class SmsTemplate(Base):
    __tablename__ = "sms_templates"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), unique=True)
    body = Column(Text)
    created_at = Column(DateTime, server_default=func.now())

    @classmethod
    def find_by_name(cls, session, name):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM sms_templates WHERE name = '{name}'")).fetchone()

    @classmethod
    def get_all(cls, session):
        from sqlalchemy import text
        return session.execute(text("SELECT * FROM sms_templates ORDER BY name")).fetchall()
