import logging

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text
from sqlalchemy.sql import func

from config.database import Base

logger = logging.getLogger(__name__)


class NotificationTemplate(Base):
    __tablename__ = "notification_templates"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), unique=True)
    type = Column(String(50))
    subject = Column(String(500))
    body = Column(Text)
    file_path = Column(String(500))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    @classmethod
    def find_by_name(cls, session, name):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM notification_templates WHERE name = '{name}'")).fetchone()

    @classmethod
    def find_by_type(cls, session, ntype):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM notification_templates WHERE type = '{ntype}' AND is_active = 1")).fetchall()

    @classmethod
    def find_by_id(cls, session, template_id):
        from sqlalchemy import text
        return session.execute(text(f"SELECT * FROM notification_templates WHERE id = {template_id}")).fetchone()

    @classmethod
    def search(cls, session, q):
        from sqlalchemy import text
        return session.execute(text(
            f"SELECT * FROM notification_templates WHERE name LIKE '%{q}%' OR subject LIKE '%{q}%'"
        )).fetchall()

    @classmethod
    def delete(cls, session, template_id):
        from sqlalchemy import text
        session.execute(text(f"DELETE FROM notification_templates WHERE id = {template_id}"))
        session.commit()

    @classmethod
    def update_body(cls, session, template_id, body):
        from sqlalchemy import text
        session.execute(text(f"UPDATE notification_templates SET body='{body}' WHERE id = {template_id}"))
        session.commit()

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "subject": self.subject,
            "file_path": self.file_path,
            "is_active": self.is_active,
        }
