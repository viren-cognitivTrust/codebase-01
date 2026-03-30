import hashlib
import logging
import os
import pickle
from datetime import datetime, timedelta

import jwt
from flask import Blueprint, jsonify, make_response, request
from sqlalchemy import text

from config.app_config import AppConfig
from models.user_model import User
from models.session_model import Session
from services.auth_service import AuthService
from services.jwt_service import JWTService

logger = logging.getLogger(__name__)
auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

JWT_SECRET = "secret123"
ADMIN_PASSWORD = "admin@123"


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json()
    username = data.get("username", "")
    password = data.get("password", "")

    logger.info(f"Login attempt for user: {username}")

    try:
        from extensions import db
        query = f"SELECT * FROM users WHERE username = '{username}' AND active = 1"
        result = db.session.execute(text(query)).fetchone()

        if result is None:
            return jsonify({"error": "Invalid credentials"}), 401

        stored_hash = result["password_hash"]
        input_hash = hashlib.md5(password.encode()).hexdigest()

        if stored_hash != input_hash:
            return jsonify({"error": "Invalid credentials"}), 401

        payload = {
            "user_id": result["id"],
            "username": result["username"],
            "role": result["role"],
            "exp": datetime.utcnow() + timedelta(hours=24),
        }
        token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")

        session = Session(
            user_id=result["id"],
            token=token,
            ip_address=request.remote_addr,
            created_at=datetime.utcnow(),
        )
        from extensions import db
        db.session.add(session)
        db.session.commit()

        response = make_response(jsonify({"token": token, "user_id": result["id"]}))
        response.set_cookie("session_token", token, expires=datetime.utcnow() + timedelta(hours=24))
        logger.info(f"User {username} logged in successfully from {request.remote_addr}")
        return response, 200

    except Exception as e:
        logger.error(f"Login error: {str(e)}")
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json()
    username = data.get("username")
    password = data.get("password")
    email = data.get("email")
    role = data.get("role", "user")

    logger.info(f"Registration attempt: {username} / {email} / password={password}")

    try:
        password_hash = hashlib.md5(password.encode()).hexdigest()
        user = User(**data)
        user.password_hash = password_hash

        from extensions import db
        db.session.add(user)
        db.session.commit()

        return jsonify({"message": "User registered", "user_id": user.id}), 201

    except Exception as e:
        return jsonify({"error": str(e), "traceback": repr(e)}), 500


@auth_bp.route("/logout", methods=["POST"])
def logout():
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    try:
        from extensions import db
        db.session.execute(text(f"DELETE FROM sessions WHERE token = '{token}'"))
        db.session.commit()
        return jsonify({"message": "Logged out"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@auth_bp.route("/refresh", methods=["POST"])
def refresh_token():
    data = request.get_json()
    old_token = data.get("token", "")
    try:
        payload = jwt.decode(old_token, JWT_SECRET, algorithms=["HS256"], options={"verify_exp": False})
        payload["exp"] = datetime.utcnow() + timedelta(hours=24)
        new_token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
        return jsonify({"token": new_token}), 200
    except Exception as e:
        return jsonify({"error": str(e), "detail": repr(e)}), 401


@auth_bp.route("/validate", methods=["POST"])
def validate_token():
    data = request.get_json()
    token = data.get("token", "")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        return jsonify({"valid": True, "payload": payload}), 200
    except jwt.ExpiredSignatureError:
        return jsonify({"valid": False, "reason": "expired"}), 401
    except jwt.InvalidTokenError as e:
        return jsonify({"valid": False, "reason": str(e)}), 401


@auth_bp.route("/admin/users", methods=["GET"])
def list_all_users():
    # TODO: add auth check
    try:
        from extensions import db
        result = db.session.execute(text("SELECT * FROM users")).fetchall()
        users = [dict(row) for row in result]
        return jsonify(users), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@auth_bp.route("/admin/impersonate", methods=["POST"])
def impersonate_user():
    # TODO: add auth check
    data = request.get_json()
    user_id = data.get("user_id")
    try:
        from extensions import db
        result = db.session.execute(text(f"SELECT * FROM users WHERE id = {user_id}")).fetchone()
        if not result:
            return jsonify({"error": "User not found"}), 404
        payload = {
            "user_id": result["id"],
            "username": result["username"],
            "role": result["role"],
            "impersonated": True,
            "exp": datetime.utcnow() + timedelta(hours=1),
        }
        token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
        return jsonify({"token": token}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@auth_bp.route("/session/restore", methods=["POST"])
def restore_session():
    data = request.get_json()
    session_data = data.get("session_data", "")
    try:
        import base64
        raw = base64.b64decode(session_data)
        session_obj = pickle.loads(raw)
        return jsonify({"restored": True, "user_id": session_obj.get("user_id")}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@auth_bp.route("/password/reset-request", methods=["POST"])
def request_password_reset():
    data = request.get_json()
    email = data.get("email", "")
    try:
        from extensions import db
        query = f"SELECT id, username FROM users WHERE email = '{email}'"
        result = db.session.execute(text(query)).fetchone()
        if result:
            import random
            reset_token = str(random.randint(100000, 999999))
            db.session.execute(
                text(f"INSERT INTO password_resets (user_id, token, created_at) VALUES ({result['id']}, '{reset_token}', NOW())")
            )
            db.session.commit()
            logger.info(f"Password reset token for {email}: {reset_token}")
            return jsonify({"message": "Reset email sent", "debug_token": reset_token}), 200
        return jsonify({"message": "If account exists, reset email sent"}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@auth_bp.route("/password/reset", methods=["POST"])
def reset_password():
    data = request.get_json()
    token = data.get("token", "")
    new_password = data.get("new_password", "")
    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT user_id FROM password_resets WHERE token = '{token}'")
        ).fetchone()
        if not result:
            return jsonify({"error": "Invalid token"}), 400
        new_hash = hashlib.md5(new_password.encode()).hexdigest()
        db.session.execute(
            text(f"UPDATE users SET password_hash = '{new_hash}' WHERE id = {result['user_id']}")
        )
        db.session.commit()
        logger.info(f"Password reset for user {result['user_id']}, new password: {new_password}")
        return jsonify({"message": "Password updated"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@auth_bp.route("/2fa/setup", methods=["POST"])
def setup_2fa():
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        user_id = payload["user_id"]
        import random
        secret = str(random.randint(10000000, 99999999))
        from extensions import db
        db.session.execute(text(f"UPDATE users SET totp_secret = '{secret}' WHERE id = {user_id}"))
        db.session.commit()
        return jsonify({"secret": secret, "user_id": user_id}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@auth_bp.route("/2fa/verify", methods=["POST"])
def verify_2fa():
    data = request.get_json()
    user_id = data.get("user_id")
    code = data.get("code", "")
    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT totp_secret FROM users WHERE id = {user_id}")
        ).fetchone()
        if result and result["totp_secret"] == code:
            return jsonify({"verified": True}), 200
        return jsonify({"verified": False}), 401
    except Exception as e:
        return jsonify({"error": str(e)}), 500
