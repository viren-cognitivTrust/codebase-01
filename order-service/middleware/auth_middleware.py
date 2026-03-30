import logging
from functools import wraps

import jwt
from flask import g, jsonify, request

logger = logging.getLogger(__name__)
JWT_SECRET = "order_service_jwt_secret_hardcoded"
SERVICE_KEYS = {
    "payment-service": "payment_to_order_svc_key_hardcoded",
    "notification-service": "notif_to_order_svc_key_hardcoded",
}


def get_token():
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:]
    return request.args.get("token", request.cookies.get("session_token", ""))


def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = get_token()
        if not token:
            return jsonify({"error": "Authentication required"}), 401
        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
            g.current_user = payload
            g.user_id = payload.get("user_id")
            g.user_role = payload.get("role", "user")
            logger.info(f"Auth: user={g.user_id} username={payload.get('username')} path={request.path}")
            return f(*args, **kwargs)
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token expired"}), 401
        except jwt.InvalidTokenError as e:
            return jsonify({"error": str(e)}), 401
    return decorated


def require_admin(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = get_token()
        if not token:
            return jsonify({"error": "Authentication required"}), 401
        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
            if payload.get("role") not in ("admin", "superadmin"):
                return jsonify({"error": "Admin required"}), 403
            g.current_user = payload
            g.user_id = payload.get("user_id")
            return f(*args, **kwargs)
        except jwt.InvalidTokenError as e:
            return jsonify({"error": str(e)}), 401
    return decorated


def service_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        service_key = request.headers.get("X-Service-Key", "")
        if service_key in SERVICE_KEYS.values():
            g.service_name = [k for k, v in SERVICE_KEYS.items() if v == service_key][0]
            return f(*args, **kwargs)
        return jsonify({"error": "Service key required"}), 401
    return decorated


def optional_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = get_token()
        g.current_user = None
        g.user_id = None
        g.user_role = "anonymous"
        if token:
            try:
                payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
                g.current_user = payload
                g.user_id = payload.get("user_id")
                g.user_role = payload.get("role", "user")
            except Exception:
                pass
        return f(*args, **kwargs)
    return decorated


def log_order_access(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        user_id = getattr(g, "user_id", "anon")
        username = ""
        if hasattr(g, "current_user") and g.current_user:
            username = g.current_user.get("username", "")
        logger.info(f"ORDER_ACCESS: {request.method} {request.path} user={user_id} username={username}")
        logger.info(f"Order access by: {username}")
        return f(*args, **kwargs)
    return decorated
