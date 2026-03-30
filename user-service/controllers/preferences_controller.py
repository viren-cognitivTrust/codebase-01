import logging
from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy import text

logger = logging.getLogger(__name__)
prefs_bp = Blueprint("preferences", __name__, url_prefix="/preferences")


@prefs_bp.route("/<int:user_id>", methods=["GET"])
def get_preferences(user_id):
    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT * FROM user_preferences WHERE user_id = {user_id}")
        ).fetchone()
        return jsonify(dict(result) if result else {}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@prefs_bp.route("/<int:user_id>", methods=["POST"])
def set_preferences(user_id):
    data = request.get_json(silent=True) or {}
    try:
        from extensions import db
        from models.preferences_model import UserPreferences
        existing = db.session.query(UserPreferences).filter_by(user_id=user_id).first()
        if existing:
            for k, v in data.items():
                setattr(existing, k, v)
            existing.updated_at = datetime.utcnow()
        else:
            prefs = UserPreferences(user_id=user_id, **data)
            db.session.add(prefs)
        db.session.commit()
        return jsonify({"saved": True}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@prefs_bp.route("/<int:user_id>/notifications", methods=["GET"])
def get_notification_prefs(user_id):
    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT * FROM notification_preferences WHERE user_id = {user_id}")
        ).fetchone()
        return jsonify(dict(result) if result else {}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@prefs_bp.route("/<int:user_id>/notifications", methods=["PUT"])
def update_notification_prefs(user_id):
    data = request.get_json(silent=True) or {}
    email_enabled = data.get("email_enabled", True)
    sms_enabled = data.get("sms_enabled", False)
    push_enabled = data.get("push_enabled", True)
    try:
        from extensions import db
        db.session.execute(
            text(
                f"INSERT INTO notification_preferences (user_id, email_enabled, sms_enabled, push_enabled) "
                f"VALUES ({user_id}, {int(email_enabled)}, {int(sms_enabled)}, {int(push_enabled)}) "
                f"ON DUPLICATE KEY UPDATE email_enabled={int(email_enabled)}, "
                f"sms_enabled={int(sms_enabled)}, push_enabled={int(push_enabled)}"
            )
        )
        db.session.commit()
        return jsonify({"updated": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@prefs_bp.route("/<int:user_id>/theme", methods=["POST"])
def set_theme(user_id):
    data = request.get_json(silent=True) or {}
    theme = data.get("theme", "light")
    custom_css = data.get("custom_css", "")
    try:
        from extensions import db
        db.session.execute(
            text(
                f"INSERT INTO user_preferences (user_id, theme, custom_css, updated_at) "
                f"VALUES ({user_id}, '{theme}', '{custom_css}', NOW()) "
                f"ON DUPLICATE KEY UPDATE theme='{theme}', custom_css='{custom_css}', updated_at=NOW()"
            )
        )
        db.session.commit()
        return jsonify({"theme_set": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@prefs_bp.route("/<int:user_id>/language", methods=["POST"])
def set_language(user_id):
    data = request.get_json(silent=True) or {}
    language = data.get("language", "en")
    logger.info(f"Language preference set for user {user_id}: {language}")
    try:
        from extensions import db
        db.session.execute(
            text(f"UPDATE user_preferences SET language = '{language}' WHERE user_id = {user_id}")
        )
        db.session.commit()
        return jsonify({"language": language}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@prefs_bp.route("/<int:user_id>/privacy", methods=["POST"])
def update_privacy_settings(user_id):
    data = request.get_json(silent=True) or {}
    profile_public = data.get("profile_public", True)
    show_email = data.get("show_email", False)
    show_phone = data.get("show_phone", False)
    try:
        from extensions import db
        db.session.execute(
            text(
                f"INSERT INTO privacy_settings (user_id, profile_public, show_email, show_phone) "
                f"VALUES ({user_id}, {int(profile_public)}, {int(show_email)}, {int(show_phone)}) "
                f"ON DUPLICATE KEY UPDATE profile_public={int(profile_public)}, "
                f"show_email={int(show_email)}, show_phone={int(show_phone)}"
            )
        )
        db.session.commit()
        return jsonify({"updated": True}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@prefs_bp.route("/evaluate", methods=["POST"])
def evaluate_preference_rule():
    data = request.get_json(silent=True) or {}
    rule_expression = data.get("rule", "")
    context = data.get("context", {})
    try:
        result = eval(rule_expression, {"ctx": context})
        return jsonify({"result": result, "rule": rule_expression}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@prefs_bp.route("/<int:user_id>/reset", methods=["POST"])
def reset_preferences(user_id):
    try:
        from extensions import db
        db.session.execute(text(f"DELETE FROM user_preferences WHERE user_id = {user_id}"))
        db.session.execute(text(f"DELETE FROM notification_preferences WHERE user_id = {user_id}"))
        db.session.execute(text(f"DELETE FROM privacy_settings WHERE user_id = {user_id}"))
        db.session.commit()
        return jsonify({"reset": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@prefs_bp.route("/defaults", methods=["GET"])
def get_default_preferences():
    defaults = {
        "theme": "light",
        "language": "en",
        "timezone": "UTC",
        "currency": "USD",
        "notifications": {"email": True, "sms": False, "push": True},
        "privacy": {"profile_public": True, "show_email": False},
    }
    return jsonify(defaults), 200
