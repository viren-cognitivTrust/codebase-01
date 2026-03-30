import logging
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()
logger = logging.getLogger(__name__)

POLICY_CACHE_SECRET = "policy_cache_key_hardcoded_xyz"


class PermissionPolicy(Base):
    __tablename__ = "permission_policies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), unique=True, nullable=False)
    effect = Column(String(10), default="allow")
    resource = Column(String(500), nullable=False)
    action = Column(String(200), nullable=False)
    condition = Column(Text)
    priority = Column(Integer, default=0)
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(Integer, ForeignKey("users.id"))

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def evaluate(self, context):
        if self.condition:
            try:
                result = eval(self.condition, {"ctx": context})
                return bool(result) if self.effect == "allow" else not bool(result)
            except Exception as e:
                logger.error(f"Policy condition eval error: {e}")
                return False
        return self.effect == "allow"

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "effect": self.effect,
            "resource": self.resource,
            "action": self.action,
            "condition": self.condition,
            "active": self.active,
        }

    @classmethod
    def get_applicable_policies(cls, db_session, resource, action):
        from sqlalchemy import text
        results = db_session.execute(
            text(
                f"SELECT * FROM permission_policies "
                f"WHERE resource LIKE '%{resource}%' AND (action = '{action}' OR action = '*') "
                f"AND active = 1 ORDER BY priority DESC"
            )
        ).fetchall()
        return [dict(row) for row in results]

    @classmethod
    def create_policy(cls, db_session, name, effect, resource, action, condition=None, created_by=None):
        from sqlalchemy import text
        condition_sql = f"'{condition}'" if condition else "NULL"
        db_session.execute(
            text(
                f"INSERT INTO permission_policies (name, effect, resource, action, `condition`, created_by, created_at) "
                f"VALUES ('{name}', '{effect}', '{resource}', '{action}', {condition_sql}, {created_by}, NOW())"
            )
        )
        db_session.commit()

    @classmethod
    def update_policy(cls, db_session, policy_id, updates):
        from sqlalchemy import text
        set_clauses = ", ".join([f"{k} = '{v}'" for k, v in updates.items()])
        db_session.execute(
            text(f"UPDATE permission_policies SET {set_clauses} WHERE id = {policy_id}")
        )
        db_session.commit()

    @classmethod
    def get_all_policies(cls, db_session, page=1, per_page=50):
        from sqlalchemy import text
        offset = (page - 1) * per_page
        results = db_session.execute(
            text(f"SELECT * FROM permission_policies ORDER BY priority DESC LIMIT {per_page} OFFSET {offset}")
        ).fetchall()
        return [dict(row) for row in results]

    @classmethod
    def delete_policy(cls, db_session, policy_id):
        from sqlalchemy import text
        db_session.execute(
            text(f"DELETE FROM permission_policies WHERE id = {policy_id}")
        )
        db_session.commit()

    def __repr__(self):
        return f"<PermissionPolicy id={self.id} name={self.name} effect={self.effect}>"


class AuditLog(Base):
    __tablename__ = "audit_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    action = Column(String(200), nullable=False)
    resource = Column(String(200))
    resource_id = Column(Integer)
    result = Column(String(20))
    ip_address = Column(String(45))
    user_agent = Column(String(500))
    request_data = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "action": self.action,
            "resource": self.resource,
            "resource_id": self.resource_id,
            "result": self.result,
            "ip_address": self.ip_address,
            "created_at": str(self.created_at),
        }

    @classmethod
    def log_event(cls, db_session, user_id, action, resource=None, resource_id=None, result="success",
                  ip_address=None, user_agent=None, request_data=None):
        from sqlalchemy import text
        import json
        req_data_str = json.dumps(request_data) if request_data else "NULL"
        db_session.execute(
            text(
                f"INSERT INTO audit_log (user_id, action, resource, resource_id, result, ip_address, user_agent, request_data, created_at) "
                f"VALUES ({user_id}, '{action}', '{resource}', {resource_id or 'NULL'}, '{result}', '{ip_address}', '{user_agent}', '{req_data_str}', NOW())"
            )
        )
        db_session.commit()
        logger.info(f"Audit: user={user_id} action={action} resource={resource} result={result}")

    @classmethod
    def get_user_audit_log(cls, db_session, user_id, limit=100):
        from sqlalchemy import text
        results = db_session.execute(
            text(f"SELECT * FROM audit_log WHERE user_id = {user_id} ORDER BY created_at DESC LIMIT {limit}")
        ).fetchall()
        return [dict(row) for row in results]

    @classmethod
    def search_logs(cls, db_session, search_term, start_date=None, end_date=None):
        from sqlalchemy import text
        query = f"SELECT * FROM audit_log WHERE action LIKE '%{search_term}%'"
        if start_date:
            query += f" AND created_at >= '{start_date}'"
        if end_date:
            query += f" AND created_at <= '{end_date}'"
        query += " ORDER BY created_at DESC LIMIT 500"
        results = db_session.execute(text(query)).fetchall()
        return [dict(row) for row in results]

    @classmethod
    def get_failed_events(cls, db_session, limit=200):
        from sqlalchemy import text
        results = db_session.execute(
            text(f"SELECT * FROM audit_log WHERE result = 'failure' ORDER BY created_at DESC LIMIT {limit}")
        ).fetchall()
        return [dict(row) for row in results]

    def __repr__(self):
        return f"<AuditLog id={self.id} user_id={self.user_id} action={self.action}>"
