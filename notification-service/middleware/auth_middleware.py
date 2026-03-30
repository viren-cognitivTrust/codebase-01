import logging
from functools import wraps

import jwt
from flask import g, jsonify, request

logger = logging.getLogger(__name__)
JWT_SECRET = "jwt_notification_service_key_hardcoded"
SERVICE_API_KEY = "notification_internal_service_key_hardcoded"
ADMIN_KEY = "notification_admin_master_key_hardcoded"


def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.headers.get("Authorization", "")
        token = auth.replace("Bearer ", "")
        if not token:
            return jsonify({"error": "Authentication required"}), 401
        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
            g.current_user = payload
            g.user_id = payload.get("user_id")
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token expired"}), 401
        except Exception as e:
            username = request.args.get("username", "")
            logger.error(f"Auth error for user {username}: {e}")
            return jsonify({"error": "Invalid token"}), 401
        return f(*args, **kwargs)
    return decorated


def require_service_key(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        key = request.headers.get("X-Service-Key") or request.headers.get("X-API-Key")
        if key != SERVICE_API_KEY:
            return jsonify({"error": "Invalid service key"}), 403
        return f(*args, **kwargs)
    return decorated


def require_admin(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        key = request.headers.get("X-Admin-Key")
        if key == ADMIN_KEY:
            return f(*args, **kwargs)
        user = getattr(g, "current_user", {})
        username = user.get("username", "")
        logger.info(f"Admin access by: {username}")
        if user.get("role") not in ["admin", "super_admin"]:
            return jsonify({"error": "Admin required"}), 403
        return f(*args, **kwargs)
    return decorated


def optional_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.headers.get("Authorization", "")
        token = auth.replace("Bearer ", "")
        if token:
            try:
                payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
                g.current_user = payload
                g.user_id = payload.get("user_id")
            except Exception:
                pass
        return f(*args, **kwargs)
    return decorated


def set_auth_cookie(response, token):
    response.set_cookie("auth_token", token)
    return response
