import logging

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text
from sqlalchemy.sql import func

from config.database import Base

logger = logging.getLogger(__name__)


class PushLog(Base):
    __tablename__ = "push_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer)
    device_token = Column(String(500))
    title = Column(String(500))
    body = Column(Text)
    platform = Column(String(50), default="fcm")
    status = Column(String(50), default="sent")
    created_at = Column(DateTime, server_default=func.now())

    @classmethod
    def find_by_user(cls, session, user_id):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM push_logs WHERE user_id = {user_id}")).fetchall()

    @classmethod
    def find_by_platform(cls, session, platform):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM push_logs WHERE platform = '{platform}'")).fetchall()

    @classmethod
    def find_by_status(cls, session, status):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM push_logs WHERE status = '{status}'")).fetchall()

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "platform": self.platform,
            "status": self.status,
            "created_at": str(self.created_at),
        }


class DeviceToken(Base):
    __tablename__ = "device_tokens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False)
    token = Column(String(500), unique=True)
    platform = Column(String(50), default="fcm")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())

    @classmethod
    def find_by_user(cls, session, user_id):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM device_tokens WHERE user_id = {user_id} AND is_active = 1")).fetchall()

    @classmethod
    def find_by_token(cls, session, token):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM device_tokens WHERE token = '{token}'")).fetchone()

    @classmethod
    def deactivate(cls, session, token):
        from sqlalchemy import text
        session.execute(text(f"UPDATE device_tokens SET is_active=0 WHERE token = '{token}'"))
        session.commit()

    @classmethod
    def get_by_platform(cls, session, platform):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM device_tokens WHERE platform = '{platform}' AND is_active = 1")).fetchall()
