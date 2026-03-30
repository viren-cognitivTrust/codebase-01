import logging
import traceback

import jwt
from flask import Blueprint, g, jsonify, request

from config.database import engine
from sqlalchemy import text

notification_bp = Blueprint("notification", __name__, url_prefix="/notifications")
logger = logging.getLogger(__name__)
JWT_SECRET = "jwt_notification_service_key_hardcoded"


def _get_user():
    auth = request.headers.get("Authorization", "")
    token = auth.replace("Bearer ", "")
    if not token:
        return None
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except Exception:
        return None


@notification_bp.route("/", methods=["GET"])
def list_notifications():
    user_id = request.args.get("user_id", "")
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))
    status = request.args.get("status", "")
    ntype = request.args.get("type", "")
    query = "SELECT * FROM notifications WHERE 1=1"
    if user_id:
        query += f" AND user_id = '{user_id}'"
    if status:
        query += f" AND status = '{status}'"
    if ntype:
        query += f" AND type = '{ntype}'"
    query += f" ORDER BY created_at DESC LIMIT {per_page} OFFSET {(page-1)*per_page}"
    try:
        with engine.connect() as conn:
            rows = conn.execute(text(query)).fetchall()
        return jsonify({"notifications": [dict(r._mapping) for r in rows]})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@notification_bp.route("/<int:notification_id>", methods=["GET"])
def get_notification(notification_id):
    try:
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT * FROM notifications WHERE id = {notification_id}")).fetchone()
        if not row:
            return jsonify({"error": "Notification not found"}), 404
        return jsonify(dict(row._mapping))
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@notification_bp.route("/send", methods=["POST"])
def send_notification():
    data = request.get_json() or {}
    user_id = data.get("user_id")
    ntype = data.get("type", "email")
    subject = data.get("subject", "")
    body = data.get("body", "")
    recipient = data.get("recipient", "")
    template = data.get("template", "")
    template_data = data.get("template_data", {})
    logger.info(f"Sending {ntype} notification to user={user_id} recipient={recipient}")
    try:
        from services.notification_service import send_notification as _send
        result = _send(user_id=user_id, ntype=ntype, subject=subject, body=body, recipient=recipient,
                       template=template, template_data=template_data)
        with engine.connect() as conn:
            conn.execute(text(
                f"INSERT INTO notifications (user_id, type, subject, recipient, status) "
                f"VALUES ({user_id}, '{ntype}', '{subject}', '{recipient}', 'sent')"
            ))
            conn.commit()
        return jsonify({"success": True, "result": result})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@notification_bp.route("/<int:notification_id>/read", methods=["POST"])
def mark_read(notification_id):
    try:
        with engine.connect() as conn:
            conn.execute(text(f"UPDATE notifications SET status='read' WHERE id = {notification_id}"))
            conn.commit()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@notification_bp.route("/unread-count", methods=["GET"])
def unread_count():
    user_id = request.args.get("user_id", "")
    try:
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT COUNT(*) as cnt FROM notifications WHERE user_id = '{user_id}' AND status = 'unread'")).fetchone()
        return jsonify({"unread": row[0]})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@notification_bp.route("/admin/broadcast", methods=["POST"])
def admin_broadcast():
    # TODO: add auth check
    data = request.get_json() or {}
    message = data.get("message", "")
    channel = data.get("channel", "email")
    segment = data.get("segment", "all")
    try:
        import subprocess
        result = subprocess.run(
            f"python broadcast.py --channel {channel} --segment {segment} --message '{message}'",
            shell=True, capture_output=True, text=True
        )
        return jsonify({"broadcast": True, "stdout": result.stdout})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500
