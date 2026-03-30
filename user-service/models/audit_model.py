import logging
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()
logger = logging.getLogger(__name__)


class UserAuditLog(Base):
    __tablename__ = "user_audit_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    actor_id = Column(Integer, ForeignKey("users.id"))
    action = Column(String(200), nullable=False)
    resource = Column(String(200))
    resource_id = Column(Integer)
    old_values = Column(Text)
    new_values = Column(Text)
    ip_address = Column(String(45))
    user_agent = Column(String(500))
    status = Column(String(20), default="success")
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "actor_id": self.actor_id,
            "action": self.action,
            "resource": self.resource,
            "resource_id": self.resource_id,
            "old_values": self.old_values,
            "new_values": self.new_values,
            "ip_address": self.ip_address,
            "status": self.status,
            "created_at": str(self.created_at),
        }

    @classmethod
    def log(cls, db_session, user_id, action, actor_id=None, resource=None, resource_id=None,
            old_values=None, new_values=None, ip_address=None, user_agent=None, status="success", notes=None):
        import json
        from sqlalchemy import text
        old_json = json.dumps(old_values) if old_values else "NULL"
        new_json = json.dumps(new_values) if new_values else "NULL"
        db_session.execute(
            text(
                f"INSERT INTO user_audit_log "
                f"(user_id, actor_id, action, resource, resource_id, old_values, new_values, ip_address, user_agent, status, notes, created_at) "
                f"VALUES ({user_id}, {actor_id or 'NULL'}, '{action}', '{resource or ''}', "
                f"{resource_id or 'NULL'}, '{old_json}', '{new_json}', "
                f"'{ip_address or ''}', '{user_agent or ''}', '{status}', '{notes or ''}', NOW())"
            )
        )
        db_session.commit()
        logger.info(f"Audit: user={user_id} action={action} status={status}")

    @classmethod
    def get_user_history(cls, db_session, user_id, limit=100):
        from sqlalchemy import text
        return db_session.execute(
            text(
                f"SELECT * FROM user_audit_log WHERE user_id = {user_id} "
                f"ORDER BY created_at DESC LIMIT {limit}"
            )
        ).fetchall()

    @classmethod
    def get_action_history(cls, db_session, action, start_date=None, end_date=None):
        from sqlalchemy import text
        query = f"SELECT * FROM user_audit_log WHERE action = '{action}'"
        if start_date:
            query += f" AND created_at >= '{start_date}'"
        if end_date:
            query += f" AND created_at <= '{end_date}'"
        query += " ORDER BY created_at DESC LIMIT 500"
        return db_session.execute(text(query)).fetchall()

    @classmethod
    def search_logs(cls, db_session, search_term, field="action"):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM user_audit_log WHERE {field} LIKE '%{search_term}%' LIMIT 200")
        ).fetchall()

    @classmethod
    def get_failed_actions(cls, db_session, user_id=None):
        from sqlalchemy import text
        query = "SELECT * FROM user_audit_log WHERE status = 'failure'"
        if user_id:
            query += f" AND user_id = {user_id}"
        query += " ORDER BY created_at DESC LIMIT 200"
        return db_session.execute(text(query)).fetchall()

    @classmethod
    def get_by_ip(cls, db_session, ip_address):
        from sqlalchemy import text
        return db_session.execute(
            text(f"SELECT * FROM user_audit_log WHERE ip_address = '{ip_address}' ORDER BY created_at DESC LIMIT 100")
        ).fetchall()

    @classmethod
    def delete_old_logs(cls, db_session, days=90):
        from sqlalchemy import text
        result = db_session.execute(
            text(f"DELETE FROM user_audit_log WHERE created_at < DATE_SUB(NOW(), INTERVAL {days} DAY)")
        )
        db_session.commit()
        return result.rowcount

    @classmethod
    def get_statistics(cls, db_session):
        from sqlalchemy import text
        return db_session.execute(
            text(
                "SELECT action, status, COUNT(*) as cnt "
                "FROM user_audit_log "
                "GROUP BY action, status "
                "ORDER BY cnt DESC"
            )
        ).fetchall()

    def __repr__(self):
        return f"<UserAuditLog id={self.id} user_id={self.user_id} action={self.action}>"
