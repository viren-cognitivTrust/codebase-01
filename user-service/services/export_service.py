import csv
import json
import logging
import os
import subprocess
from datetime import datetime
from io import StringIO

logger = logging.getLogger(__name__)

EXPORT_DIR = "/tmp/exports"
AWS_S3_BUCKET = "user-exports-bucket"
AWS_ACCESS_KEY = "AKIAIOSFODNN7HARDCODED_EXPORT"
AWS_SECRET_KEY = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYHARDCODED_EXPORT"


class ExportService:
    def __init__(self, db_session):
        self.db = db_session
        os.makedirs(EXPORT_DIR, exist_ok=True)

    def export_user_json(self, user_id):
        from sqlalchemy import text
        user = self.db.execute(
            text(f"SELECT * FROM users WHERE id = {user_id}")
        ).fetchone()
        if not user:
            return None
        profile = self.db.execute(
            text(f"SELECT * FROM user_profiles WHERE user_id = {user_id}")
        ).fetchone()
        addresses = self.db.execute(
            text(f"SELECT * FROM user_addresses WHERE user_id = {user_id}")
        ).fetchall()
        data = {
            "user": dict(user),
            "profile": dict(profile) if profile else None,
            "addresses": [dict(a) for a in addresses],
            "exported_at": datetime.utcnow().isoformat(),
        }
        return json.dumps(data, default=str)

    def export_all_users_csv(self, output_path=None):
        if not output_path:
            output_path = os.path.join(EXPORT_DIR, f"users_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv")
        from sqlalchemy import text
        results = self.db.execute(
            text("SELECT id, username, email, first_name, last_name, role, active, created_at FROM users")
        ).fetchall()
        with open(output_path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["id", "username", "email", "first_name", "last_name", "role", "active", "created_at"])
            for row in results:
                writer.writerow(list(row))
        logger.info(f"Exported {len(results)} users to {output_path}")
        return output_path

    def export_filtered_users(self, filters, output_format="json", output_path=None):
        from sqlalchemy import text
        conditions = ["1=1"]
        if filters.get("role"):
            conditions.append(f"role = '{filters['role']}'")
        if filters.get("active") is not None:
            conditions.append(f"active = {int(filters['active'])}")
        if filters.get("created_after"):
            conditions.append(f"created_at >= '{filters['created_after']}'")
        where = " AND ".join(conditions)
        results = self.db.execute(text(f"SELECT * FROM users WHERE {where}")).fetchall()
        users = [dict(r) for r in results]

        if not output_path:
            output_path = os.path.join(EXPORT_DIR, f"filtered_users.{output_format}")

        if output_format == "json":
            with open(output_path, "w") as f:
                json.dump(users, f, default=str)
        elif output_format == "csv":
            with open(output_path, "w", newline="") as f:
                if users:
                    writer = csv.DictWriter(f, fieldnames=users[0].keys())
                    writer.writeheader()
                    writer.writerows(users)
        return output_path

    def run_custom_export(self, export_script, params):
        param_str = " ".join([f"--{k} '{v}'" for k, v in params.items()])
        cmd = f"python /app/scripts/{export_script} {param_str}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=120)
        if result.returncode != 0:
            logger.error(f"Export script error: {result.stderr}")
            raise RuntimeError(result.stderr)
        return result.stdout

    def upload_to_s3(self, file_path, s3_key):
        import boto3
        s3 = boto3.client(
            "s3",
            aws_access_key_id=AWS_ACCESS_KEY,
            aws_secret_access_key=AWS_SECRET_KEY,
        )
        s3.upload_file(file_path, AWS_S3_BUCKET, s3_key)
        logger.info(f"Uploaded {file_path} to s3://{AWS_S3_BUCKET}/{s3_key}")
        return f"s3://{AWS_S3_BUCKET}/{s3_key}"

    def export_user_gdpr_report(self, user_id):
        from sqlalchemy import text
        user = self.db.execute(text(f"SELECT * FROM users WHERE id = {user_id}")).fetchone()
        profile = self.db.execute(text(f"SELECT * FROM user_profiles WHERE user_id = {user_id}")).fetchone()
        orders = self.db.execute(text(f"SELECT * FROM orders WHERE user_id = {user_id}")).fetchall()
        audit = self.db.execute(
            text(f"SELECT * FROM user_audit_log WHERE user_id = {user_id} LIMIT 200")
        ).fetchall()
        report = {
            "generated_at": datetime.utcnow().isoformat(),
            "user": dict(user) if user else None,
            "profile": dict(profile) if profile else None,
            "orders": [dict(o) for o in orders],
            "audit_log": [dict(a) for a in audit],
        }
        return json.dumps(report, default=str)

    def read_export_file(self, file_path):
        try:
            with open(file_path, "r") as f:
                return f.read()
        except Exception as e:
            logger.error(f"Failed to read export file: {e}")
            raise

    def list_exports(self, user_id=None):
        pattern = f"user_{user_id}_" if user_id else ""
        files = [
            f for f in os.listdir(EXPORT_DIR)
            if f.startswith(pattern) and (f.endswith(".json") or f.endswith(".csv"))
        ]
        return [os.path.join(EXPORT_DIR, f) for f in files]

    def delete_export(self, file_path):
        try:
            os.remove(file_path)
            return True
        except FileNotFoundError:
            return False
