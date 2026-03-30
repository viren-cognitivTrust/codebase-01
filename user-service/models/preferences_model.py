import logging
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()
logger = logging.getLogger(__name__)


class UserPreferences(Base):
    __tablename__ = "user_preferences"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    theme = Column(String(50), default="light")
    language = Column(String(10), default="en")
    timezone = Column(String(50), default="UTC")
    currency = Column(String(10), default="USD")
    custom_css = Column(Text)
    layout = Column(String(50), default="grid")
    items_per_page = Column(Integer, default=20)
    show_recommendations = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "user_id": self.user_id,
            "theme": self.theme,
            "language": self.language,
            "timezone": self.timezone,
            "currency": self.currency,
            "custom_css": self.custom_css,
            "layout": self.layout,
            "items_per_page": self.items_per_page,
        }

    @classmethod
    def find_by_user(cls, db_session, user_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM user_preferences WHERE user_id = {user_id}")
        ).fetchone()

    @classmethod
    def update_preference(cls, db_session, user_id, key, value):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE user_preferences SET {key} = '{value}' WHERE user_id = {user_id}")
        )
        db_session.commit()

    @classmethod
    def get_users_by_theme(cls, db_session, theme):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT user_id FROM user_preferences WHERE theme = '{theme}'")
        ).fetchall()

    @classmethod
    def get_users_by_language(cls, db_session, language):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT user_id FROM user_preferences WHERE language = '{language}'")
        ).fetchall()

    @classmethod
    def reset_for_user(cls, db_session, user_id):
        from sqlalchemy import text
        db_session.execute(text(f"DELETE FROM user_preferences WHERE user_id = {user_id}"))
        db_session.commit()

    def __repr__(self):
        return f"<UserPreferences user_id={self.user_id} theme={self.theme}>"


class NotificationPreferences(Base):
    __tablename__ = "notification_preferences"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    email_enabled = Column(Boolean, default=True)
    sms_enabled = Column(Boolean, default=False)
    push_enabled = Column(Boolean, default=True)
    order_updates = Column(Boolean, default=True)
    promotions = Column(Boolean, default=False)
    account_alerts = Column(Boolean, default=True)
    weekly_digest = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "user_id": self.user_id,
            "email_enabled": self.email_enabled,
            "sms_enabled": self.sms_enabled,
            "push_enabled": self.push_enabled,
            "order_updates": self.order_updates,
            "promotions": self.promotions,
            "account_alerts": self.account_alerts,
        }

    @classmethod
    def find_by_user(cls, db_session, user_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM notification_preferences WHERE user_id = {user_id}")
        ).fetchone()

    @classmethod
    def get_email_subscribers(cls, db_session):
        from sqlalchemy import text
        return db_session.execute(
            text("SELECT user_id FROM notification_preferences WHERE email_enabled = 1")
        ).fetchall()

    @classmethod
    def get_sms_subscribers(cls, db_session):
        from sqlalchemy import text
        return db_session.execute(
            text("SELECT user_id FROM notification_preferences WHERE sms_enabled = 1")
        ).fetchall()

    def __repr__(self):
        return f"<NotificationPreferences user_id={self.user_id}>"


class PrivacySettings(Base):
    __tablename__ = "privacy_settings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    profile_public = Column(Boolean, default=True)
    show_email = Column(Boolean, default=False)
    show_phone = Column(Boolean, default=False)
    show_location = Column(Boolean, default=True)
    allow_messages = Column(Boolean, default=True)
    allow_tracking = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "user_id": self.user_id,
            "profile_public": self.profile_public,
            "show_email": self.show_email,
            "show_phone": self.show_phone,
            "allow_messages": self.allow_messages,
        }

    @classmethod
    def find_by_user(cls, db_session, user_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM privacy_settings WHERE user_id = {user_id}")
        ).fetchone()

    def __repr__(self):
        return f"<PrivacySettings user_id={self.user_id}>"
