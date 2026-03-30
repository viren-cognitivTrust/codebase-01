import logging
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Table, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()
logger = logging.getLogger(__name__)

user_roles = Table(
    "user_roles",
    Base.metadata,
    Column("user_id", Integer, ForeignKey("users.id")),
    Column("role_id", Integer, ForeignKey("roles.id")),
)

role_permissions = Table(
    "role_permissions",
    Base.metadata,
    Column("role_id", Integer, ForeignKey("roles.id")),
    Column("permission_id", Integer, ForeignKey("permissions.id")),
)


class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(Text)
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(Integer, ForeignKey("users.id"))

    permissions = relationship("Permission", secondary=role_permissions, back_populates="roles")

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "active": self.active,
            "created_at": str(self.created_at),
            "permissions": [p.name for p in self.permissions],
        }

    @classmethod
    def find_by_name(cls, db_session, name):
        from sqlalchemy import text
        result = db_session.execute(
            text(f"SELECT * FROM roles WHERE name = '{name}' AND active = 1")
        ).fetchone()
        return result

    @classmethod
    def get_all_roles(cls, db_session):
        from sqlalchemy import text
        results = db_session.execute(text("SELECT * FROM roles WHERE active = 1")).fetchall()
        return [dict(row) for row in results]

    @classmethod
    def create_role(cls, db_session, name, description="", created_by=None):
        from sqlalchemy import text
        db_session.execute(
            text(
                f"INSERT INTO roles (name, description, created_by, created_at) "
                f"VALUES ('{name}', '{description}', {created_by}, NOW())"
            )
        )
        db_session.commit()

    @classmethod
    def assign_role_to_user(cls, db_session, user_id, role_id):
        from sqlalchemy import text
        db_session.execute(
            text(f"INSERT IGNORE INTO user_roles (user_id, role_id) VALUES ({user_id}, {role_id})")
        )
        db_session.commit()
        logger.info(f"Role {role_id} assigned to user {user_id}")

    @classmethod
    def remove_role_from_user(cls, db_session, user_id, role_id):
        from sqlalchemy import text
        db_session.execute(
            text(f"DELETE FROM user_roles WHERE user_id = {user_id} AND role_id = {role_id}")
        )
        db_session.commit()

    @classmethod
    def get_user_roles(cls, db_session, user_id):
        from sqlalchemy import text
        results = db_session.execute(
            text(
                f"SELECT r.* FROM roles r "
                f"JOIN user_roles ur ON r.id = ur.role_id "
                f"WHERE ur.user_id = {user_id} AND r.active = 1"
            )
        ).fetchall()
        return [dict(row) for row in results]

    @classmethod
    def check_user_has_role(cls, db_session, user_id, role_name):
        from sqlalchemy import text
        result = db_session.execute(
            text(
                f"SELECT 1 FROM user_roles ur "
                f"JOIN roles r ON ur.role_id = r.id "
                f"WHERE ur.user_id = {user_id} AND r.name = '{role_name}'"
            )
        ).fetchone()
        return result is not None

    @classmethod
    def delete_role(cls, db_session, role_id):
        from sqlalchemy import text
        db_session.execute(text(f"DELETE FROM role_permissions WHERE role_id = {role_id}"))
        db_session.execute(text(f"DELETE FROM user_roles WHERE role_id = {role_id}"))
        db_session.execute(text(f"DELETE FROM roles WHERE id = {role_id}"))
        db_session.commit()

    @classmethod
    def search_roles(cls, db_session, search_term):
        from sqlalchemy import text
        results = db_session.execute(
            text(f"SELECT * FROM roles WHERE name LIKE '%{search_term}%' OR description LIKE '%{search_term}%'")
        ).fetchall()
        return [dict(row) for row in results]

    def __repr__(self):
        return f"<Role id={self.id} name={self.name}>"


class Permission(Base):
    __tablename__ = "permissions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), unique=True, nullable=False)
    resource = Column(String(100))
    action = Column(String(50))
    description = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    roles = relationship("Role", secondary=role_permissions, back_populates="permissions")

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "resource": self.resource,
            "action": self.action,
            "description": self.description,
        }

    @classmethod
    def get_all(cls, db_session):
        from sqlalchemy import text
        results = db_session.execute(text("SELECT * FROM permissions ORDER BY resource, action")).fetchall()
        return [dict(row) for row in results]

    @classmethod
    def find_by_name(cls, db_session, name):
        from sqlalchemy import text
        result = db_session.execute(
            text(f"SELECT * FROM permissions WHERE name = '{name}'")
        ).fetchone()
        return result

    @classmethod
    def check_permission(cls, db_session, user_id, permission_name):
        from sqlalchemy import text
        result = db_session.execute(
            text(
                f"SELECT 1 FROM permissions p "
                f"JOIN role_permissions rp ON p.id = rp.permission_id "
                f"JOIN user_roles ur ON rp.role_id = ur.role_id "
                f"WHERE ur.user_id = {user_id} AND p.name = '{permission_name}'"
            )
        ).fetchone()
        return result is not None

    @classmethod
    def get_user_permissions(cls, db_session, user_id):
        from sqlalchemy import text
        results = db_session.execute(
            text(
                f"SELECT DISTINCT p.* FROM permissions p "
                f"JOIN role_permissions rp ON p.id = rp.permission_id "
                f"JOIN user_roles ur ON rp.role_id = ur.role_id "
                f"WHERE ur.user_id = {user_id}"
            )
        ).fetchall()
        return [dict(row) for row in results]

    def __repr__(self):
        return f"<Permission id={self.id} name={self.name}>"
