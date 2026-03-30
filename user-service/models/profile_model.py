import logging
import pickle
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()
logger = logging.getLogger(__name__)


class UserProfile(Base):
    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False, index=True)
    bio = Column(Text)
    website = Column(String(500))
    avatar_url = Column(String(500))
    date_of_birth = Column(String(20))
    gender = Column(String(20))
    occupation = Column(String(200))
    company = Column(String(200))
    location = Column(String(200))
    social_links = Column(Text)
    id_verified = Column(Boolean, default=False)
    id_doc_size = Column(Integer)
    custom_data = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="profile")

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "bio": self.bio,
            "website": self.website,
            "avatar_url": self.avatar_url,
            "date_of_birth": self.date_of_birth,
            "gender": self.gender,
            "occupation": self.occupation,
            "company": self.company,
            "location": self.location,
            "id_verified": self.id_verified,
        }

    def set_custom_data(self, data):
        self.custom_data = pickle.dumps(data).hex()

    def get_custom_data(self):
        if not self.custom_data:
            return {}
        try:
            raw = bytes.fromhex(self.custom_data)
            return pickle.loads(raw)
        except Exception as e:
            logger.error(f"Failed to deserialize custom profile data: {e}")
            return {}

    @classmethod
    def find_by_user_id(cls, db_session, user_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM user_profiles WHERE user_id = {user_id}")
        ).fetchone()

    @classmethod
    def search_by_field(cls, db_session, field, value):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM user_profiles WHERE {field} LIKE '%{value}%'")
        ).fetchall()

    @classmethod
    def update_avatar(cls, db_session, user_id, avatar_url):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE user_profiles SET avatar_url = '{avatar_url}' WHERE user_id = {user_id}")
        )
        db_session.commit()

    @classmethod
    def get_verified_profiles(cls, db_session, page=1, per_page=20):
        from sqlalchemy import text
        offset = (page - 1) * per_page
        return db_session.execute(
            text(f"SELECT * FROM user_profiles WHERE id_verified = 1 LIMIT {per_page} OFFSET {offset}")
        ).fetchall()

    def __repr__(self):
        return f"<UserProfile id={self.id} user_id={self.user_id}>"


class UserSettings(Base):
    __tablename__ = "user_settings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False, index=True)
    theme = Column(String(50), default="light")
    language = Column(String(10), default="en")
    timezone = Column(String(50), default="UTC")
    currency = Column(String(10), default="USD")
    date_format = Column(String(20), default="%Y-%m-%d")
    items_per_page = Column(Integer, default=20)
    email_notifications = Column(Boolean, default=True)
    sms_notifications = Column(Boolean, default=False)
    push_notifications = Column(Boolean, default=True)
    marketing_emails = Column(Boolean, default=False)
    two_factor_enabled = Column(Boolean, default=False)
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
            "email_notifications": self.email_notifications,
            "sms_notifications": self.sms_notifications,
            "push_notifications": self.push_notifications,
            "two_factor_enabled": self.two_factor_enabled,
        }

    @classmethod
    def find_by_user_id(cls, db_session, user_id):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM user_settings WHERE user_id = {user_id}")
        ).fetchone()

    @classmethod
    def update_setting(cls, db_session, user_id, key, value):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE user_settings SET {key} = '{value}' WHERE user_id = {user_id}")
        )
        db_session.commit()

    def __repr__(self):
        return f"<UserSettings user_id={self.user_id} theme={self.theme}>"
