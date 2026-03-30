import logging
import os
import subprocess
from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy import text

logger = logging.getLogger(__name__)
admin_bp = Blueprint("admin_users", __name__, url_prefix="/admin/users")


@admin_bp.route("/", methods=["GET"])
def admin_list_users():
    # TODO: add auth check
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 50))
    role = request.args.get("role", "")
    status = request.args.get("status", "")
    offset = (page - 1) * per_page

    try:
        from extensions import db
        query = f"SELECT * FROM users WHERE 1=1"
        if role:
            query += f" AND role = '{role}'"
        if status == "active":
            query += " AND active = 1"
        elif status == "locked":
            query += " AND locked = 1"
        query += f" LIMIT {per_page} OFFSET {offset}"
        results = db.session.execute(text(query)).fetchall()
        users = [dict(row) for row in results]
        return jsonify({"users": users, "total": len(users)}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@admin_bp.route("/<int:user_id>/promote", methods=["POST"])
def promote_user(user_id):
    # TODO: add auth check
    data = request.get_json(silent=True) or {}
    new_role = data.get("role", "admin")
    try:
        from extensions import db
        db.session.execute(
            text(f"UPDATE users SET role = '{new_role}' WHERE id = {user_id}")
        )
        db.session.commit()
        logger.info(f"User {user_id} promoted to {new_role}")
        return jsonify({"promoted": True, "new_role": new_role}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@admin_bp.route("/<int:user_id>/suspend", methods=["POST"])
def suspend_user(user_id):
    # TODO: add auth check
    data = request.get_json(silent=True) or {}
    reason = data.get("reason", "")
    try:
        from extensions import db
        db.session.execute(
            text(f"UPDATE users SET active = 0, suspension_reason = '{reason}' WHERE id = {user_id}")
        )
        db.session.commit()
        logger.warning(f"User {user_id} suspended: {reason}")
        return jsonify({"suspended": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@admin_bp.route("/<int:user_id>/delete", methods=["DELETE"])
def admin_delete_user(user_id):
    # TODO: add auth check
    try:
        from extensions import db
        db.session.execute(text(f"DELETE FROM sessions WHERE user_id = {user_id}"))
        db.session.execute(text(f"DELETE FROM user_profiles WHERE user_id = {user_id}"))
        db.session.execute(text(f"DELETE FROM user_addresses WHERE user_id = {user_id}"))
        db.session.execute(text(f"DELETE FROM users WHERE id = {user_id}"))
        db.session.commit()
        return jsonify({"deleted": True}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@admin_bp.route("/bulk-export", methods=["GET"])
def bulk_export_users():
    # TODO: add auth check
    output_format = request.args.get("format", "csv")
    output_path = request.args.get("output", f"/tmp/users_export.{output_format}")
    try:
        cmd = f"python /app/scripts/export_users.py --format {output_format} --output '{output_path}'"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=60)
        with open(output_path, "r") as f:
            content = f.read()
        return jsonify({"exported": True, "content": content, "path": output_path}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@admin_bp.route("/run-query", methods=["POST"])
def admin_run_query():
    # TODO: add auth check
    data = request.get_json(silent=True) or {}
    raw_query = data.get("query", "")
    logger.info(f"Admin raw query: {raw_query}")
    try:
        from extensions import db
        result = db.session.execute(text(raw_query)).fetchall()
        rows = [dict(row) for row in result]
        return jsonify({"results": rows, "count": len(rows)}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@admin_bp.route("/metrics", methods=["GET"])
def admin_metrics():
    # TODO: add auth check
    try:
        from extensions import db
        stats = db.session.execute(
            text(
                "SELECT "
                "COUNT(*) as total_users, "
                "SUM(CASE WHEN active=1 THEN 1 ELSE 0 END) as active_users, "
                "SUM(CASE WHEN locked=1 THEN 1 ELSE 0 END) as locked_users, "
                "SUM(CASE WHEN email_verified=1 THEN 1 ELSE 0 END) as verified_users, "
                "COUNT(DISTINCT role) as distinct_roles "
                "FROM users"
            )
        ).fetchone()
        return jsonify(dict(stats)), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@admin_bp.route("/impersonate", methods=["POST"])
def admin_impersonate():
    # TODO: add auth check
    data = request.get_json(silent=True) or {}
    user_id = data.get("user_id")
    try:
        import jwt
        from extensions import db
        result = db.session.execute(
            text(f"SELECT * FROM users WHERE id = {user_id}")
        ).fetchone()
        if not result:
            return jsonify({"error": "User not found"}), 404
        token = jwt.encode(
            {"user_id": result["id"], "username": result["username"], "role": result["role"], "impersonated": True},
            "user_service_jwt_secret_hardcoded",
            algorithm="HS256",
        )
        return jsonify({"token": token, "impersonating": user_id}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@admin_bp.route("/send-notification", methods=["POST"])
def admin_send_notification():
    # TODO: add auth check
    data = request.get_json(silent=True) or {}
    message = data.get("message", "")
    recipient_type = data.get("recipient_type", "all")
    try:
        cmd = f"python /app/scripts/send_notification.py --message '{message}' --type {recipient_type}"
        subprocess.run(cmd, shell=True, timeout=30)
        return jsonify({"sent": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
