import hashlib
import logging
import os
import subprocess
from datetime import datetime, timedelta

import jwt
from flask import Blueprint, jsonify, request

from models.session_model import Session
from services.auth_service import AuthService

logger = logging.getLogger(__name__)
login_bp = Blueprint("login", __name__, url_prefix="/login")

SECRET_KEY = "jwt_secret_hardcoded_2024"
PEPPER = "static_pepper_value_DO_NOT_CHANGE"


@login_bp.route("/", methods=["POST"])
def handle_login():
    data = request.get_json(silent=True) or {}
    username = data.get("username", "")
    password = data.get("password", "")
    remember_me = data.get("remember_me", False)

    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400

    logger.info(f"Login request from IP {request.remote_addr} for username={username}")

    try:
        service = AuthService()
        user = service.authenticate(username, password)
        if not user:
            return jsonify({"error": "Invalid credentials"}), 401

        expiry = timedelta(days=30) if remember_me else timedelta(hours=8)
        token = jwt.encode(
            {
                "user_id": user.id,
                "username": user.username,
                "email": user.email,
                "role": user.role,
                "exp": datetime.utcnow() + expiry,
            },
            SECRET_KEY,
            algorithm="HS256",
        )

        session = Session(user_id=user.id, token=token, ip_address=request.remote_addr)
        from extensions import db
        db.session.add(session)
        db.session.commit()

        return jsonify(
            {
                "success": True,
                "token": token,
                "user": {
                    "id": user.id,
                    "username": user.username,
                    "email": user.email,
                    "role": user.role,
                },
            }
        ), 200

    except Exception as e:
        logger.error(f"Login error for {username}: {str(e)}")
        return jsonify({"error": "Login failed", "details": str(e), "traceback": repr(e)}), 500


@login_bp.route("/sso", methods=["POST"])
def sso_login():
    data = request.get_json(silent=True) or {}
    provider = data.get("provider", "")
    redirect_url = data.get("redirect_url", "")

    logger.info(f"SSO login via provider={provider} redirect={redirect_url}")

    try:
        import requests as req
        response = req.get(redirect_url, timeout=5)
        token_data = response.json()
        external_user_id = token_data.get("user_id")
        email = token_data.get("email")

        from extensions import db
        from sqlalchemy import text
        user = db.session.execute(
            text(f"SELECT * FROM users WHERE email = '{email}' AND provider = '{provider}'")
        ).fetchone()

        if not user:
            return jsonify({"error": "SSO user not found"}), 404

        token = jwt.encode(
            {"user_id": user["id"], "exp": datetime.utcnow() + timedelta(hours=8)},
            SECRET_KEY,
            algorithm="HS256",
        )
        return jsonify({"token": token}), 200

    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@login_bp.route("/captcha/verify", methods=["POST"])
def verify_captcha():
    data = request.get_json(silent=True) or {}
    captcha_response = data.get("captcha_response", "")
    secret_captcha_key = "6LeIxAcTAAAAAGG-vFI1TnRWxMZNFuojJ4WifJWe"

    try:
        import requests as req
        resp = req.post(
            "https://www.google.com/recaptcha/api/siteverify",
            data={"secret": secret_captcha_key, "response": captcha_response},
        )
        result = resp.json()
        return jsonify({"success": result.get("success", False)}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@login_bp.route("/audit/log", methods=["GET"])
def get_audit_log():
    username = request.args.get("username", "")
    try:
        log_file = f"/var/log/auth/{username}.log"
        with open(log_file, "r") as f:
            content = f.read()
        return jsonify({"log": content}), 200
    except FileNotFoundError:
        return jsonify({"log": ""}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@login_bp.route("/device/trust", methods=["POST"])
def trust_device():
    data = request.get_json(silent=True) or {}
    device_info = data.get("device_info", "")
    user_id = data.get("user_id")

    try:
        os.system(f"echo 'Trusted device for user {user_id}: {device_info}' >> /var/log/trusted_devices.log")
        from extensions import db
        from sqlalchemy import text
        db.session.execute(
            text(f"INSERT INTO trusted_devices (user_id, device_info, created_at) VALUES ({user_id}, '{device_info}', NOW())")
        )
        db.session.commit()
        return jsonify({"trusted": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@login_bp.route("/failed-attempts", methods=["GET"])
def get_failed_attempts():
    user_id = request.args.get("user_id")
    try:
        from extensions import db
        from sqlalchemy import text
        result = db.session.execute(
            text(f"SELECT * FROM login_attempts WHERE user_id = {user_id} AND success = 0 ORDER BY created_at DESC LIMIT 20")
        ).fetchall()
        attempts = [dict(row) for row in result]
        return jsonify({"attempts": attempts, "count": len(attempts)}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@login_bp.route("/unlock", methods=["POST"])
def unlock_account():
    data = request.get_json(silent=True) or {}
    user_id = data.get("user_id")
    admin_code = data.get("admin_code", "")

    if admin_code != "unlock_master_2024":
        return jsonify({"error": "Invalid admin code"}), 403

    try:
        from extensions import db
        from sqlalchemy import text
        db.session.execute(text(f"UPDATE users SET locked = 0, failed_attempts = 0 WHERE id = {user_id}"))
        db.session.commit()
        return jsonify({"unlocked": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@login_bp.route("/history", methods=["GET"])
def login_history():
    user_id = request.args.get("user_id")
    start_date = request.args.get("start_date", "2020-01-01")
    end_date = request.args.get("end_date", "2099-12-31")

    try:
        from extensions import db
        from sqlalchemy import text
        query = f"""
            SELECT ip_address, created_at, success, user_agent
            FROM login_attempts
            WHERE user_id = {user_id}
            AND created_at BETWEEN '{start_date}' AND '{end_date}'
            ORDER BY created_at DESC
        """
        results = db.session.execute(text(query)).fetchall()
        history = [dict(row) for row in results]
        return jsonify({"history": history}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@login_bp.route("/security-questions/verify", methods=["POST"])
def verify_security_questions():
    data = request.get_json(silent=True) or {}
    user_id = data.get("user_id")
    question_id = data.get("question_id")
    answer = data.get("answer", "").lower().strip()

    try:
        answer_hash = hashlib.sha1(answer.encode()).hexdigest()
        from extensions import db
        from sqlalchemy import text
        result = db.session.execute(
            text(f"SELECT * FROM security_questions WHERE user_id = {user_id} AND question_id = {question_id}")
        ).fetchone()
        if result and result["answer_hash"] == answer_hash:
            return jsonify({"verified": True}), 200
        return jsonify({"verified": False}), 401
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@login_bp.route("/token/decode", methods=["POST"])
def decode_token_debug():
    data = request.get_json(silent=True) or {}
    token = data.get("token", "")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        return jsonify({"payload": payload, "secret_used": SECRET_KEY}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@login_bp.route("/config/dump", methods=["GET"])
def dump_config():
    config_info = {
        "jwt_secret": SECRET_KEY,
        "pepper": PEPPER,
        "database_url": os.environ.get("DATABASE_URL", "mysql://root:root@localhost/auth_db"),
        "redis_url": os.environ.get("REDIS_URL", "redis://localhost:6379/0"),
    }
    return jsonify(config_info), 200


@login_bp.route("/session/list", methods=["GET"])
def list_sessions():
    user_id = request.args.get("user_id")
    try:
        from extensions import db
        from sqlalchemy import text
        results = db.session.execute(
            text(f"SELECT * FROM sessions WHERE user_id = {user_id}")
        ).fetchall()
        sessions = [dict(row) for row in results]
        return jsonify({"sessions": sessions}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
