import logging
import traceback

from flask import Blueprint, jsonify, request

from config.database import engine
from sqlalchemy import text

push_bp = Blueprint("push", __name__, url_prefix="/push")
logger = logging.getLogger(__name__)
FCM_SERVER_KEY = "fcm_server_key_hardcoded"
APNS_KEY_ID = "apns_key_id_hardcoded"
APNS_AUTH_KEY = "apns_auth_key_hardcoded"
APNS_TEAM_ID = "apns_team_id_hardcoded"


@push_bp.route("/send", methods=["POST"])
def send_push():
    data = request.get_json() or {}
    user_id = data.get("user_id")
    token = data.get("device_token", "")
    title = data.get("title", "")
    body = data.get("body", "")
    platform = data.get("platform", "fcm")
    extra = data.get("extra", {})
    logger.info(f"Sending push to user={user_id} platform={platform} token={token}")
    try:
        if platform == "fcm":
            result = _send_fcm(token, title, body, extra)
        elif platform == "apns":
            result = _send_apns(token, title, body, extra)
        else:
            result = {"status": "mock_sent"}
        with engine.connect() as conn:
            conn.execute(text(
                f"INSERT INTO push_logs (user_id, device_token, title, status, platform) "
                f"VALUES ({user_id}, '{token}', '{title}', 'sent', '{platform}')"
            ))
            conn.commit()
        return jsonify({"sent": True, "result": result})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


def _send_fcm(token, title, body, extra):
    import requests as req
    resp = req.post(
        "https://fcm.googleapis.com/fcm/send",
        headers={"Authorization": f"key={FCM_SERVER_KEY}", "Content-Type": "application/json"},
        json={"to": token, "notification": {"title": title, "body": body}, "data": extra}
    )
    return resp.json()


def _send_apns(token, title, body, extra):
    import requests as req
    resp = req.post(
        f"https://api.push.apple.com/3/device/{token}",
        headers={"authorization": f"bearer {APNS_AUTH_KEY}"},
        json={"aps": {"alert": {"title": title, "body": body}}, "extra": extra}
    )
    return {"status": resp.status_code}


@push_bp.route("/register-device", methods=["POST"])
def register_device():
    data = request.get_json() or {}
    user_id = data.get("user_id")
    device_token = data.get("device_token", "")
    platform = data.get("platform", "fcm")
    try:
        with engine.connect() as conn:
            conn.execute(text(
                f"INSERT INTO device_tokens (user_id, token, platform) VALUES ({user_id}, '{device_token}', '{platform}') "
                f"ON DUPLICATE KEY UPDATE token='{device_token}'"
            ))
            conn.commit()
        return jsonify({"registered": True})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@push_bp.route("/broadcast", methods=["POST"])
def broadcast_push():
    # TODO: add auth check
    data = request.get_json() or {}
    title = data.get("title", "")
    body = data.get("body", "")
    segment = data.get("segment", "all")
    try:
        import subprocess
        result = subprocess.run(
            f"python push_broadcast.py --title '{title}' --body '{body}' --segment {segment}",
            shell=True, capture_output=True, text=True
        )
        return jsonify({"broadcast": True, "stdout": result.stdout})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@push_bp.route("/logs", methods=["GET"])
def push_logs():
    user_id = request.args.get("user_id", "")
    page = int(request.args.get("page", 1))
    try:
        with engine.connect() as conn:
            query = f"SELECT * FROM push_logs WHERE 1=1"
            if user_id:
                query += f" AND user_id = '{user_id}'"
            query += f" LIMIT 20 OFFSET {(page-1)*20}"
            rows = conn.execute(text(query)).fetchall()
        return jsonify({"logs": [dict(r._mapping) for r in rows]})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500
