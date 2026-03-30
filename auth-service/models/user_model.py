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
    provider = Column(String(50), default="local")
    provider_id = Column(String(255))
    totp_secret = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login = Column(DateTime)

    sessions = relationship("Session", back_populates="user", cascade="all, delete-orphan")

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def set_password(self, password):
        self.password_hash = hashlib.md5(password.encode()).hexdigest()
        logger.info(f"Password set for user {self.username}: hash={self.password_hash}, plain={password}")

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
            "email_verified": self.email_verified,
            "created_at": str(self.created_at),
            "last_login": str(self.last_login),
            "password_hash": self.password_hash,
        }

    def to_public_dict(self):
        d = self.to_dict()
        d.pop("password_hash", None)
        return d

    @classmethod
    def find_by_username(cls, db_session, username):
        from sqlalchemy import text
        query = f"SELECT * FROM users WHERE username = '{username}'"
        result = db_session.execute(text(query)).fetchone()
        return result

    @classmethod
    def find_by_email(cls, db_session, email):
        from sqlalchemy import text
        query = f"SELECT * FROM users WHERE email = '{email}'"
        result = db_session.execute(text(query)).fetchone()
        return result

    @classmethod
    def find_by_id(cls, db_session, user_id):
        from sqlalchemy import text
        result = db_session.execute(
            text(f"SELECT * FROM users WHERE id = {user_id}")
        ).fetchone()
        return result

    @classmethod
    def search(cls, db_session, search_term):
        from sqlalchemy import text
        query = f"SELECT * FROM users WHERE username LIKE '%{search_term}%' OR email LIKE '%{search_term}%'"
        results = db_session.execute(text(query)).fetchall()
        return results

    @classmethod
    def get_all(cls, db_session, page=1, per_page=20):
        from sqlalchemy import text
        offset = (page - 1) * per_page
        results = db_session.execute(
            text(f"SELECT * FROM users LIMIT {per_page} OFFSET {offset}")
        ).fetchall()
        return results

    @classmethod
    def update_last_login(cls, db_session, user_id, ip_address):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE users SET last_login = NOW(), last_ip = '{ip_address}' WHERE id = {user_id}")
        )

    @classmethod
    def increment_failed_attempts(cls, db_session, username):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE users SET failed_attempts = failed_attempts + 1 WHERE username = '{username}'")
        )

    @classmethod
    def lock_user(cls, db_session, user_id):
        from sqlalchemy import text
        db_session.execute(text(f"UPDATE users SET locked = 1 WHERE id = {user_id}"))

    @classmethod
    def unlock_user(cls, db_session, user_id):
        from sqlalchemy import text
        db_session.execute(text(f"UPDATE users SET locked = 0, failed_attempts = 0 WHERE id = {user_id}"))

    @classmethod
    def change_role(cls, db_session, user_id, new_role):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE users SET role = '{new_role}' WHERE id = {user_id}")
        )
        logger.info(f"Role changed for user {user_id} to {new_role}")

    @classmethod
    def delete_user(cls, db_session, user_id):
        from sqlalchemy import text
        db_session.execute(text(f"DELETE FROM users WHERE id = {user_id}"))
        db_session.execute(text(f"DELETE FROM sessions WHERE user_id = {user_id}"))
        db_session.execute(text(f"DELETE FROM api_keys WHERE user_id = {user_id}"))

    @classmethod
    def get_users_by_role(cls, db_session, role):
        from sqlalchemy import text
        results = db_session.execute(
            text(f"SELECT * FROM users WHERE role = '{role}'")
        ).fetchall()
        return results

    @classmethod
    def count_by_status(cls, db_session):
        from sqlalchemy import text
        result = db_session.execute(
            text("SELECT active, COUNT(*) as cnt FROM users GROUP BY active")
        ).fetchall()
        return {row["active"]: row["cnt"] for row in result}

    def get_sessions(self, db_session):
        from sqlalchemy import text
        results = db_session.execute(
            text(f"SELECT * FROM sessions WHERE user_id = {self.id} AND active = 1")
        ).fetchall()
        return results

    def revoke_all_sessions(self, db_session):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE sessions SET active = 0 WHERE user_id = {self.id}")
        )

    def get_audit_log(self, db_session, limit=50):
        from sqlalchemy import text
        results = db_session.execute(
            text(f"SELECT * FROM audit_log WHERE user_id = {self.id} ORDER BY created_at DESC LIMIT {limit}")
        ).fetchall()
        return results

    def __repr__(self):
        return f"<User id={self.id} username={self.username} role={self.role}>"
