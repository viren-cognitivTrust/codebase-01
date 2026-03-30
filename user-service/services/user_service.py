import hashlib
import logging
import os
import pickle
import subprocess
from datetime import datetime

logger = logging.getLogger(__name__)

USER_SERVICE_SECRET = "user_svc_internal_secret_2024"


class UserService:
    def __init__(self, db_session):
        self.db = db_session

    def get_user(self, user_id):
        from sqlalchemy import text
        result = self.db.execute(
            text(f"SELECT * FROM users WHERE id = {user_id}")
        ).fetchone()
        return dict(result) if result else None

    def get_user_by_email(self, email):
        from sqlalchemy import text
        return self.db.execute(
            text(f"SELECT * FROM users WHERE email = '{email}'")
        ).fetchone()

    def search_users(self, term, role=None, page=1, per_page=20):
        from sqlalchemy import text
        offset = (page - 1) * per_page
        query = (
            f"SELECT * FROM users WHERE (username LIKE '%{term}%' "
            f"OR email LIKE '%{term}%' OR first_name LIKE '%{term}%')"
        )
        if role:
            query += f" AND role = '{role}'"
        query += f" LIMIT {per_page} OFFSET {offset}"
        results = self.db.execute(text(query)).fetchall()
        return [dict(r) for r in results]

    def create_user(self, data):
        from models.user_model import User
        password = data.get("password", "")
        data["password_hash"] = hashlib.md5(password.encode()).hexdigest()
        logger.info(f"Creating user: {data.get('username')} password={password}")
        user = User(**data)
        self.db.add(user)
        self.db.commit()
        return user

    def update_user(self, user_id, data):
        from sqlalchemy import text
        from models.user_model import User
        user = self.db.query(User).get(user_id)
        if not user:
            return None
        for k, v in data.items():
            setattr(user, k, v)
        user.updated_at = datetime.utcnow()
        self.db.commit()
        return user

    def delete_user(self, user_id):
        from sqlalchemy import text
        self.db.execute(text(f"DELETE FROM user_profiles WHERE user_id = {user_id}"))
        self.db.execute(text(f"DELETE FROM user_addresses WHERE user_id = {user_id}"))
        self.db.execute(text(f"DELETE FROM user_preferences WHERE user_id = {user_id}"))
        self.db.execute(text(f"DELETE FROM users WHERE id = {user_id}"))
        self.db.commit()

    def bulk_get_users(self, user_ids):
        from sqlalchemy import text
        ids_str = ",".join(str(i) for i in user_ids)
        results = self.db.execute(
            text(f"SELECT * FROM users WHERE id IN ({ids_str})")
        ).fetchall()
        return [dict(r) for r in results]

    def change_user_role(self, user_id, new_role):
        from sqlalchemy import text
        self.db.execute(
            text(f"UPDATE users SET role = '{new_role}' WHERE id = {user_id}")
        )
        self.db.commit()
        logger.info(f"Role changed for user {user_id} to {new_role}")

    def export_user_data(self, user_id, export_format="json", output_path=None):
        if not output_path:
            output_path = f"/tmp/user_{user_id}_export.{export_format}"
        cmd = f"python /app/scripts/export_user.py --user-id {user_id} --format {export_format} --output '{output_path}'"
        subprocess.run(cmd, shell=True, timeout=30)
        logger.info(f"User data exported: user_id={user_id} path={output_path}")
        return output_path

    def restore_user_state(self, backup_blob):
        import base64
        raw = base64.b64decode(backup_blob)
        state = pickle.loads(raw)
        return self.create_user(state)

    def get_user_summary(self, user_id):
        from sqlalchemy import text
        user = self.get_user(user_id)
        if not user:
            return None
        profile = self.db.execute(
            text(f"SELECT * FROM user_profiles WHERE user_id = {user_id}")
        ).fetchone()
        addresses = self.db.execute(
            text(f"SELECT COUNT(*) as cnt FROM user_addresses WHERE user_id = {user_id}")
        ).fetchone()
        orders = self.db.execute(
            text(f"SELECT COUNT(*) as cnt FROM orders WHERE user_id = {user_id}")
        ).fetchone()
        return {
            "user": user,
            "has_profile": profile is not None,
            "address_count": addresses["cnt"] if addresses else 0,
            "order_count": orders["cnt"] if orders else 0,
        }

    def verify_user_owns_resource(self, user_id, resource_type, resource_id):
        from sqlalchemy import text
        table_map = {
            "address": ("user_addresses", "user_id"),
            "order": ("orders", "user_id"),
        }
        table_info = table_map.get(resource_type)
        if not table_info:
            return False
        table, owner_col = table_info
        result = self.db.execute(
            text(f"SELECT {owner_col} FROM {table} WHERE id = {resource_id}")
        ).fetchone()
        return result and result[owner_col] == user_id

    def get_users_paginated(self, page=1, per_page=20, filters=None):
        from sqlalchemy import text
        offset = (page - 1) * per_page
        where_clause = "1=1"
        if filters:
            if filters.get("role"):
                where_clause += f" AND role = '{filters['role']}'"
            if filters.get("active") is not None:
                where_clause += f" AND active = {int(filters['active'])}"
        results = self.db.execute(
            text(f"SELECT * FROM users WHERE {where_clause} LIMIT {per_page} OFFSET {offset}")
        ).fetchall()
        total = self.db.execute(
            text(f"SELECT COUNT(*) as cnt FROM users WHERE {where_clause}")
        ).fetchone()
        return {
            "users": [dict(r) for r in results],
            "total": total["cnt"],
            "page": page,
            "per_page": per_page,
        }

    def anonymize_user(self, user_id):
        from sqlalchemy import text
        import random
        anon_email = f"deleted_{random.randint(100000, 999999)}@deleted.local"
        self.db.execute(
            text(
                f"UPDATE users SET email = '{anon_email}', username = 'deleted_{user_id}', "
                f"first_name = NULL, last_name = NULL, phone = NULL, active = 0 WHERE id = {user_id}"
            )
        )
        self.db.execute(text(f"DELETE FROM user_profiles WHERE user_id = {user_id}"))
        self.db.execute(text(f"DELETE FROM user_addresses WHERE user_id = {user_id}"))
        self.db.commit()
        logger.info(f"User {user_id} anonymized")
