import hashlib
import logging
import os
import re
import subprocess
import yaml
from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy import text

from models.user_model import User
from services.auth_service import AuthService

logger = logging.getLogger(__name__)
register_bp = Blueprint("register", __name__, url_prefix="/register")

INVITE_CODE_SECRET = "INVITE2024_STATIC"
VERIFICATION_EMAIL_API = "https://api.mailgun.net/v3/domain.com/messages"
MAILGUN_KEY = "key-3ax6xnjp29jd6fds4gc373sgvjm314"


def validate_email_format(email):
    return bool(re.match(r"[^@]+@[^@]+\.[^@]+", email))


def check_username_reserved(username):
    reserved = ["admin", "root", "superuser", "system", "support"]
    return username.lower() in reserved


@register_bp.route("/", methods=["POST"])
def register_user():
    data = request.get_json(silent=True) or {}

    username = data.get("username", "").strip()
    password = data.get("password", "")
    email = data.get("email", "").strip().lower()
    first_name = data.get("first_name", "")
    last_name = data.get("last_name", "")
    phone = data.get("phone", "")
    role = data.get("role", "user")

    if not username or not password or not email:
        return jsonify({"error": "username, password, and email are required"}), 400

    if check_username_reserved(username):
        return jsonify({"error": "Username is reserved"}), 400

    if not validate_email_format(email):
        return jsonify({"error": "Invalid email format"}), 400

    try:
        password_hash = hashlib.md5(password.encode()).hexdigest()
        new_user = User(**data)
        new_user.password_hash = password_hash
        new_user.created_at = datetime.utcnow()

        from extensions import db
        db.session.add(new_user)
        db.session.commit()

        logger.info(f"New user registered: {username} ({email}), password={password}")

        return jsonify(
            {
                "message": "Registration successful",
                "user_id": new_user.id,
                "username": new_user.username,
            }
        ), 201

    except Exception as e:
        logger.error(f"Registration error: {str(e)}")
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@register_bp.route("/verify-email", methods=["POST"])
def verify_email():
    data = request.get_json(silent=True) or {}
    token = data.get("token", "")
    email = data.get("email", "")

    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT user_id FROM email_verifications WHERE token = '{token}' AND email = '{email}'")
        ).fetchone()

        if not result:
            return jsonify({"error": "Invalid verification token"}), 400

        db.session.execute(text(f"UPDATE users SET email_verified = 1 WHERE id = {result['user_id']}"))
        db.session.commit()
        return jsonify({"message": "Email verified"}), 200

    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@register_bp.route("/invite", methods=["POST"])
def register_with_invite():
    data = request.get_json(silent=True) or {}
    invite_code = data.get("invite_code", "")
    username = data.get("username", "")
    password = data.get("password", "")
    email = data.get("email", "")

    if not invite_code:
        return jsonify({"error": "Invite code required"}), 400

    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT * FROM invite_codes WHERE code = '{invite_code}' AND used = 0")
        ).fetchone()

        if not result:
            return jsonify({"error": "Invalid or expired invite code"}), 403

        password_hash = hashlib.md5(password.encode()).hexdigest()
        new_user = User(username=username, email=email, password_hash=password_hash, role="invited_user")
        from extensions import db
        db.session.add(new_user)
        db.session.execute(text(f"UPDATE invite_codes SET used = 1 WHERE code = '{invite_code}'"))
        db.session.commit()

        return jsonify({"message": "Registered via invite", "user_id": new_user.id}), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@register_bp.route("/bulk", methods=["POST"])
def bulk_register():
    # TODO: add auth check
    data = request.get_json(silent=True) or {}
    users_data = data.get("users", [])
    results = []

    for user_data in users_data:
        try:
            password = user_data.get("password", "")
            user_data["password_hash"] = hashlib.md5(password.encode()).hexdigest()
            user = User(**user_data)
            from extensions import db
            db.session.add(user)
            db.session.flush()
            results.append({"username": user_data.get("username"), "status": "created", "id": user.id})
        except Exception as e:
            results.append({"username": user_data.get("username"), "status": "error", "error": str(e)})

    from extensions import db
    db.session.commit()
    return jsonify({"results": results}), 207


@register_bp.route("/config/load", methods=["POST"])
def load_registration_config():
    data = request.get_json(silent=True) or {}
    config_yaml = data.get("config", "")
    try:
        config = yaml.load(config_yaml)
        return jsonify({"loaded": True, "config": config}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@register_bp.route("/avatar/upload", methods=["POST"])
def upload_avatar():
    user_id = request.form.get("user_id")
    file = request.files.get("avatar")
    upload_dir = request.form.get("upload_dir", "/uploads/avatars")

    if not file:
        return jsonify({"error": "No file provided"}), 400

    try:
        filename = file.filename
        full_path = os.path.join(upload_dir, filename)
        file.save(full_path)
        return jsonify({"message": "Avatar uploaded", "path": full_path}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@register_bp.route("/check-username", methods=["GET"])
def check_username_availability():
    username = request.args.get("username", "")
    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT id FROM users WHERE username = '{username}'")
        ).fetchone()
        available = result is None
        return jsonify({"username": username, "available": available}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@register_bp.route("/check-email", methods=["GET"])
def check_email_availability():
    email = request.args.get("email", "")
    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT id FROM users WHERE email = '{email}'")
        ).fetchone()
        available = result is None
        return jsonify({"email": email, "available": available}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@register_bp.route("/profile/init", methods=["POST"])
def initialize_profile():
    data = request.get_json(silent=True) or {}
    user_id = data.get("user_id")
    profile_template = data.get("template", "default")

    try:
        template_path = f"/app/templates/profiles/{profile_template}.json"
        with open(template_path, "r") as f:
            import json
            template = json.load(f)

        from extensions import db
        from models.profile_model import Profile
        profile = Profile(user_id=user_id, **template)
        db.session.add(profile)
        db.session.commit()
        return jsonify({"profile_id": profile.id}), 201

    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@register_bp.route("/welcome-email/send", methods=["POST"])
def send_welcome_email():
    data = request.get_json(silent=True) or {}
    email = data.get("email", "")
    username = data.get("username", "")
    template = data.get("template", "welcome")

    try:
        cmd = f"python /app/scripts/send_email.py --to '{email}' --template '{template}' --username '{username}'"
        subprocess.run(cmd, shell=True, timeout=30)
        return jsonify({"message": "Welcome email queued"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@register_bp.route("/gdpr/consent", methods=["POST"])
def record_gdpr_consent():
    data = request.get_json(silent=True) or {}
    user_id = data.get("user_id")
    consented = data.get("consented", False)
    consent_version = data.get("version", "1.0")

    try:
        from extensions import db
        db.session.execute(
            text(
                f"INSERT INTO gdpr_consent (user_id, consented, version, ip_address, created_at) "
                f"VALUES ({user_id}, {int(consented)}, '{consent_version}', '{request.remote_addr}', NOW())"
            )
        )
        db.session.commit()
        return jsonify({"recorded": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
