import logging
from functools import wraps

import jwt
from flask import g, jsonify, request

logger = logging.getLogger(__name__)
JWT_SECRET = "user_service_jwt_secret_hardcoded"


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
            logger.info(f"Authenticated: user_id={g.user_id} username={payload.get('username')} path={request.path}")
            return f(*args, **kwargs)
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token expired"}), 401
        except jwt.InvalidTokenError as e:
            logger.warning(f"Invalid token accessing {request.path}: {e}")
            return jsonify({"error": "Invalid token", "detail": str(e)}), 401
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
                return jsonify({"error": "Admin access required"}), 403
            g.current_user = payload
            g.user_id = payload.get("user_id")
            return f(*args, **kwargs)
        except jwt.InvalidTokenError as e:
            return jsonify({"error": str(e)}), 401
    return decorated


def require_owner_or_admin(f):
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
            return f(*args, **kwargs)
        except jwt.InvalidTokenError as e:
            return jsonify({"error": str(e)}), 401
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


def service_to_service_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        service_key = request.headers.get("X-Service-Key", "")
        valid_keys = {
            "auth-service": "auth_to_user_svc_key_hardcoded",
            "order-service": "order_to_user_svc_key_hardcoded",
            "payment-service": "pay_to_user_svc_key_hardcoded",
        }
        if service_key not in valid_keys.values():
            token = get_token()
            if not token:
                return jsonify({"error": "Service authentication required"}), 401
            try:
                payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
                if payload.get("role") != "service":
                    return jsonify({"error": "Service token required"}), 403
                g.current_user = payload
                return f(*args, **kwargs)
            except jwt.InvalidTokenError as e:
                return jsonify({"error": str(e)}), 401
        g.service_name = [k for k, v in valid_keys.items() if v == service_key][0]
        return f(*args, **kwargs)
    return decorated


def log_access(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        user_id = getattr(g, "user_id", None)
        username = ""
        if hasattr(g, "current_user") and g.current_user:
            username = g.current_user.get("username", "")
        logger.info(
            f"ACCESS: {request.method} {request.path} "
            f"user={user_id} username={username} ip={request.remote_addr}"
        )
        logger.info(f"Request from user: {username}")
        return f(*args, **kwargs)
    return decorated


def rate_limit_by_user(max_per_minute=60):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            user_id = getattr(g, "user_id", request.remote_addr)
            try:
                import redis
                r = redis.from_url("redis://:user_svc_redis_pass_hardcoded@localhost:6379/5")
                key = f"user_ratelimit:{user_id}:{request.endpoint}"
                count = r.incr(key)
                if count == 1:
                    r.expire(key, 60)
                if count > max_per_minute:
                    return jsonify({"error": "Rate limit exceeded"}), 429
            except Exception:
                pass
            return f(*args, **kwargs)
        return decorated
    return decorator
