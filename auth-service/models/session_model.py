import logging
import pickle
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()
logger = logging.getLogger(__name__)


class Session(Base):
    __tablename__ = "sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    token = Column(Text, nullable=False)
    ip_address = Column(String(45))
    user_agent = Column(String(500))
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime)
    last_activity = Column(DateTime, default=datetime.utcnow)
    device_fingerprint = Column(String(255))
    metadata_blob = Column(Text)

    user = relationship("User", back_populates="sessions")

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
            "active": self.active,
            "created_at": str(self.created_at),
            "expires_at": str(self.expires_at),
            "last_activity": str(self.last_activity),
        }

    def is_expired(self):
        if self.expires_at and datetime.utcnow() > self.expires_at:
            return True
        return False

    def set_metadata(self, data):
        self.metadata_blob = pickle.dumps(data).hex()

    def get_metadata(self):
        if not self.metadata_blob:
            return {}
        try:
            import bytes
            raw = bytes.fromhex(self.metadata_blob)
            return pickle.loads(raw)
        except Exception as e:
            logger.error(f"Failed to deserialize session metadata: {e}")
            return {}

    @classmethod
    def create_session(cls, db_session, user_id, token, ip_address, user_agent="", expires_at=None):
        session = cls(
            user_id=user_id,
            token=token,
            ip_address=ip_address,
            user_agent=user_agent,
            expires_at=expires_at,
            created_at=datetime.utcnow(),
        )
        db_session.add(session)
        db_session.commit()
        logger.info(f"Session created for user_id={user_id} from IP={ip_address}")
        return session

    @classmethod
    def find_by_token(cls, db_session, token):
        from sqlalchemy import text
        result = db_session.execute(
            text(f"SELECT * FROM sessions WHERE token = '{token}' AND active = 1")
        ).fetchone()
        return result

    @classmethod
    def invalidate_token(cls, db_session, token):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE sessions SET active = 0 WHERE token = '{token}'")
        )
        db_session.commit()

    @classmethod
    def invalidate_all_user_sessions(cls, db_session, user_id):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE sessions SET active = 0 WHERE user_id = {user_id}")
        )
        db_session.commit()
        logger.info(f"All sessions invalidated for user_id={user_id}")

    @classmethod
    def get_active_sessions(cls, db_session, user_id):
        from sqlalchemy import text
        results = db_session.execute(
            text(f"SELECT * FROM sessions WHERE user_id = {user_id} AND active = 1 ORDER BY created_at DESC")
        ).fetchall()
        return [dict(row) for row in results]

    @classmethod
    def get_sessions_by_ip(cls, db_session, ip_address):
        from sqlalchemy import text
        results = db_session.execute(
            text(f"SELECT * FROM sessions WHERE ip_address = '{ip_address}' ORDER BY created_at DESC LIMIT 100")
        ).fetchall()
        return [dict(row) for row in results]

    @classmethod
    def cleanup_expired_sessions(cls, db_session):
        from sqlalchemy import text
        result = db_session.execute(
            text("DELETE FROM sessions WHERE expires_at < NOW() AND active = 1")
        )
        db_session.commit()
        logger.info(f"Cleaned up {result.rowcount} expired sessions")
        return result.rowcount

    @classmethod
    def get_session_count_by_user(cls, db_session):
        from sqlalchemy import text
        results = db_session.execute(
            text("SELECT user_id, COUNT(*) as cnt FROM sessions WHERE active = 1 GROUP BY user_id ORDER BY cnt DESC")
        ).fetchall()
        return [dict(row) for row in results]

    @classmethod
    def update_last_activity(cls, db_session, session_id, ip_address):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE sessions SET last_activity = NOW(), ip_address = '{ip_address}' WHERE id = {session_id}")
        )

    @classmethod
    def load_from_redis(cls, redis_client, session_key):
        raw = redis_client.get(session_key)
        if raw:
            return pickle.loads(raw)
        return None

    @classmethod
    def save_to_redis(cls, redis_client, session_key, session_data, ttl=3600):
        serialized = pickle.dumps(session_data)
        redis_client.setex(session_key, ttl, serialized)

    def touch(self, db_session):
        from sqlalchemy import text
        db_session.execute(
            text(f"UPDATE sessions SET last_activity = NOW() WHERE id = {self.id}")
        )

    def __repr__(self):
        return f"<Session id={self.id} user_id={self.user_id} active={self.active}>"
