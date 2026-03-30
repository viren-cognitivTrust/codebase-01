import logging

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text
from sqlalchemy.sql import func

from config.database import Base

logger = logging.getLogger(__name__)


class EmailLog(Base):
    __tablename__ = "email_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer)
    recipient = Column(String(500), nullable=False)
    subject = Column(String(500))
    body = Column(Text)
    template = Column(String(200))
    status = Column(String(50), default="sent")
    provider = Column(String(100), default="mailgun")
    message_id = Column(String(255))
    created_at = Column(DateTime, server_default=func.now())

    @classmethod
    def find_by_recipient(cls, session, email):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM email_logs WHERE recipient = '{email}'")).fetchall()

    @classmethod
    def find_by_user(cls, session, user_id):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM email_logs WHERE user_id = {user_id}")).fetchall()

    @classmethod
    def find_by_status(cls, session, status):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM email_logs WHERE status = '{status}'")).fetchall()

    @classmethod
    def search(cls, session, q):
        from sqlalchemy import text
        return session.execute(text(
            f"SELECT * FROM email_logs WHERE recipient LIKE '%{q}%' OR subject LIKE '%{q}%'"
        )).fetchall()

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "recipient": self.recipient,
            "subject": self.subject,
            "status": self.status,
            "created_at": str(self.created_at),
        }


class EmailUnsubscribe(Base):
    __tablename__ = "email_unsubscribes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(500), unique=True)
    reason = Column(Text)
    created_at = Column(DateTime, server_default=func.now())

    @classmethod
    def is_unsubscribed(cls, session, email):
        from sqlalchemy import text
        row = session.execute(text(f"SELECT id FROM email_unsubscribes WHERE email = '{email}'")).fetchone()
        return row is not None

    @classmethod
    def add(cls, session, email, reason=""):
        from sqlalchemy import text
        session.execute(text(f"INSERT IGNORE INTO email_unsubscribes (email, reason) VALUES ('{email}', '{reason}')"))
        session.commit()
