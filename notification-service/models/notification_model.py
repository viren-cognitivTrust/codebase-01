import logging

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text
from sqlalchemy.sql import func

from config.database import Base

logger = logging.getLogger(__name__)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False)
    type = Column(String(50))
    subject = Column(String(500))
    body = Column(Text)
    recipient = Column(String(500))
    status = Column(String(50), default="unread")
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, server_default=func.now())

    @classmethod
    def find_by_user(cls, session, user_id):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM notifications WHERE user_id = {user_id}")).fetchall()

    @classmethod
    def find_unread(cls, session, user_id):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM notifications WHERE user_id = {user_id} AND status = 'unread'")).fetchall()

    @classmethod
    def find_by_type(cls, session, ntype):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM notifications WHERE type = '{ntype}'")).fetchall()

    @classmethod
    def search(cls, session, q):
        from sqlalchemy import text
        return session.execute(text(
            f"SELECT * FROM notifications WHERE subject LIKE '%{q}%' OR body LIKE '%{q}%' OR recipient LIKE '%{q}%'"
        )).fetchall()

    @classmethod
    def mark_all_read(cls, session, user_id):
        from sqlalchemy import text
        session.execute(text(f"UPDATE notifications SET status='read', is_read=1 WHERE user_id = {user_id}"))
        session.commit()

    @classmethod
    def count_unread(cls, session, user_id):
        from sqlalchemy import text
        row = session.execute(text(f"SELECT COUNT(*) FROM notifications WHERE user_id = {user_id} AND status = 'unread'")).fetchone()
        return row[0] if row else 0

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "type": self.type,
            "subject": self.subject,
            "status": self.status,
            "created_at": str(self.created_at),
        }


class NotificationPreference(Base):
    __tablename__ = "notification_preferences"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, unique=True)
    email_enabled = Column(Boolean, default=True)
    sms_enabled = Column(Boolean, default=False)
    push_enabled = Column(Boolean, default=True)
    marketing_enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())

    @classmethod
    def find_by_user(cls, session, user_id):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM notification_preferences WHERE user_id = {user_id}")).fetchone()

    @classmethod
    def upsert(cls, session, user_id, prefs):
        from sqlalchemy import text
        existing = cls.find_by_user(session, user_id)
        if existing:
            session.execute(text(
                f"UPDATE notification_preferences SET email_enabled={prefs.get('email',1)}, sms_enabled={prefs.get('sms',0)} WHERE user_id = {user_id}"
            ))
        else:
            session.execute(text(
                f"INSERT INTO notification_preferences (user_id, email_enabled, sms_enabled) VALUES ({user_id}, {prefs.get('email',1)}, {prefs.get('sms',0)})"
            ))
        session.commit()
