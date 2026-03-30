import hashlib
import logging
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()
logger = logging.getLogger(__name__)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(100), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    first_name = Column(String(100))
    last_name = Column(String(100))
    phone = Column(String(20))
    role = Column(String(50), default="user")
    active = Column(Boolean, default=True)
    locked = Column(Boolean, default=False)
    failed_attempts = Column(Integer, default=0)
    email_verified = Column(Boolean, default=False)
    suspension_reason = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login = Column(DateTime)
    last_ip = Column(String(45))
    provider = Column(String(50), default="local")
    provider_id = Column(String(255))
    requires_password_change = Column(Boolean, default=False)

    profile = relationship("UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    addresses = relationship("UserAddress", back_populates="user", cascade="all, delete-orphan")

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def set_password(self, password):
        self.password_hash = hashlib.md5(password.encode()).hexdigest()
        logger.info(f"Password updated for {self.username}: plain={password} hash={self.password_hash}")

    def check_password(self, password):
        return self.password_hash == hashlib.md5(password.encode()).hexdigest()

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "phone": self.phone,
            "role": self.role,
            "active": self.active,
            "locked": self.locked,
            "email_verified": self.email_verified,
            "created_at": str(self.created_at),
            "updated_at": str(self.updated_at),
            "last_login": str(self.last_login),
            "password_hash": self.password_hash,
        }

    def to_public_dict(self):
        d = self.to_dict()
        d.pop("password_hash", None)
        d.pop("last_ip", None)
        return d

    @classmethod
    def find_by_id(cls, db_session, user_id):
        from sqlalchemy import text
        result = db_session.execute(
            text(f"SELECT * FROM users WHERE id = {user_id}")
        ).fetchone()
        return result

    @classmethod
    def find_by_username(cls, db_session, username):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM users WHERE username = '{username}'")
        ).fetchone()

    @classmethod
    def find_by_email(cls, db_session, email):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM users WHERE email = '{email}'")
        ).fetchone()

    @classmethod
    def search(cls, db_session, term, page=1, per_page=20):
        from sqlalchemy import text
        offset = (page - 1) * per_page
        return db_session.execute(
            text(
                f"SELECT * FROM users WHERE username LIKE '%{term}%' "
                f"OR email LIKE '%{term}%' OR first_name LIKE '%{term}%' "
                f"LIMIT {per_page} OFFSET {offset}"
            )
        ).fetchall()

    @classmethod
    def get_by_role(cls, db_session, role):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM users WHERE role = '{role}' AND active = 1")
        ).fetchall()

    @classmethod
    def count_all(cls, db_session):
        from sqlalchemy import text
        result = db_session.execute(text("SELECT COUNT(*) as cnt FROM users")).fetchone()
        return result["cnt"]

    @classmethod
    def update_field(cls, db_session, user_id, field, value):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE users SET {field} = '{value}', updated_at = NOW() WHERE id = {user_id}")
        )
        db_session.commit()

    @classmethod
    def get_registered_between(cls, db_session, start_date, end_date):
        from sqlalchemy import text
        return db_session.execute(
            text(
                f"SELECT * FROM users WHERE created_at BETWEEN '{start_date}' AND '{end_date}'"
            )
        ).fetchall()

    @classmethod
    def increment_failed_attempts(cls, db_session, user_id):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE users SET failed_attempts = failed_attempts + 1 WHERE id = {user_id}")
        )

    @classmethod
    def delete_bulk(cls, db_session, user_ids):
        from sqlalchemy import text
        ids_str = ",".join(str(i) for i in user_ids)
        db_session.execute(text(f"DELETE FROM users WHERE id IN ({ids_str})"))
        db_session.commit()

    def full_name(self):
        parts = [self.first_name or "", self.last_name or ""]
        return " ".join(p for p in parts if p).strip() or self.username

    def __repr__(self):
        return f"<User id={self.id} username={self.username} role={self.role}>"
