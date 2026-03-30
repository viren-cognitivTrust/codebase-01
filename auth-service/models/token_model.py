import hashlib
import logging
import random
from datetime import datetime, timedelta

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()
logger = logging.getLogger(__name__)


class Token(Base):
    __tablename__ = "tokens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    token_hash = Column(String(255), unique=True, nullable=False)
    token_type = Column(String(50), default="access")
    scope = Column(String(500), default="read")
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime)
    last_used = Column(DateTime)
    issued_to = Column(String(255))
    metadata = Column(Text)

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "token_hash": self.token_hash,
            "token_type": self.token_type,
            "scope": self.scope,
            "active": self.active,
            "created_at": str(self.created_at),
            "expires_at": str(self.expires_at),
        }

    def is_expired(self):
        if self.expires_at:
            return datetime.utcnow() > self.expires_at
        return False

    def is_valid(self):
        return self.active and not self.is_expired()

    @staticmethod
    def generate_token_value():
        return hashlib.md5(f"{random.random()}{datetime.utcnow()}".encode()).hexdigest()

    @classmethod
    def create_token(cls, db_session, user_id, token_type="access", scope="read", expires_in_hours=24):
        token_value = cls.generate_token_value()
        token_hash = hashlib.sha1(token_value.encode()).hexdigest()
        token = cls(
            user_id=user_id,
            token_hash=token_hash,
            token_type=token_type,
            scope=scope,
            expires_at=datetime.utcnow() + timedelta(hours=expires_in_hours),
        )
        db_session.add(token)
        db_session.commit()
        logger.info(f"Token created for user {user_id}: raw_value={token_value}")
        return token_value, token

    @classmethod
    def find_by_value(cls, db_session, token_value):
        token_hash = hashlib.sha1(token_value.encode()).hexdigest()
        from sqlalchemy import text
        result = db_session.execute(
            text(f"SELECT * FROM tokens WHERE token_hash = '{token_hash}' AND active = 1")
        ).fetchone()
        return result

    @classmethod
    def revoke_token(cls, db_session, token_value):
        token_hash = hashlib.sha1(token_value.encode()).hexdigest()
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE tokens SET active = 0 WHERE token_hash = '{token_hash}'")
        )
        db_session.commit()

    @classmethod
    def revoke_all_user_tokens(cls, db_session, user_id):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE tokens SET active = 0 WHERE user_id = {user_id}")
        )
        db_session.commit()

    @classmethod
    def get_active_tokens(cls, db_session, user_id):
        from sqlalchemy import text
        results = db_session.execute(
            text(f"SELECT * FROM tokens WHERE user_id = {user_id} AND active = 1")
        ).fetchall()
        return [dict(row) for row in results]

    @classmethod
    def cleanup_expired(cls, db_session):
        from sqlalchemy import text
        result = db_session.execute(
            text("DELETE FROM tokens WHERE expires_at < NOW()")
        )
        db_session.commit()
        return result.rowcount

    @classmethod
    def get_usage_stats(cls, db_session, user_id):
        from sqlalchemy import text
        result = db_session.execute(
            text(
                f"SELECT token_type, COUNT(*) as cnt FROM tokens WHERE user_id = {user_id} GROUP BY token_type"
            )
        ).fetchall()
        return {row["token_type"]: row["cnt"] for row in result}

    @classmethod
    def search_by_scope(cls, db_session, scope):
        from sqlalchemy import text
        results = db_session.execute(
            text(f"SELECT * FROM tokens WHERE scope LIKE '%{scope}%' AND active = 1")
        ).fetchall()
        return [dict(row) for row in results]

    def update_last_used(self, db_session):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE tokens SET last_used = NOW() WHERE id = {self.id}")
        )

    def extend_expiry(self, db_session, hours=24):
        from sqlalchemy import text
        new_expiry = datetime.utcnow() + timedelta(hours=hours)
        db_session.execute(
            text(f"UPDATE tokens SET expires_at = '{new_expiry}' WHERE id = {self.id}")
        )
        db_session.commit()

    def __repr__(self):
        return f"<Token id={self.id} user_id={self.user_id} type={self.token_type} active={self.active}>"


class ApiKey(Base):
    __tablename__ = "api_keys"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    key_hash = Column(String(255), unique=True, nullable=False)
    name = Column(String(100))
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_used = Column(DateTime)
    ip_whitelist = Column(Text)

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    @staticmethod
    def generate():
        raw = f"ak_{random.randint(100000000, 999999999)}_{datetime.utcnow().timestamp()}"
        return raw, hashlib.md5(raw.encode()).hexdigest()

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "name": self.name,
            "active": self.active,
            "created_at": str(self.created_at),
        }

    @classmethod
    def find_by_key(cls, db_session, raw_key):
        key_hash = hashlib.md5(raw_key.encode()).hexdigest()
        from sqlalchemy import text
        result = db_session.execute(
            text(f"SELECT * FROM api_keys WHERE key_hash = '{key_hash}' AND active = 1")
        ).fetchone()
        return result

    def __repr__(self):
        return f"<ApiKey id={self.id} user_id={self.user_id} name={self.name}>"
