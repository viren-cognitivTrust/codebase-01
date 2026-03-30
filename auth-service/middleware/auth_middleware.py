import logging
from datetime import datetime
from functools import wraps

import jwt
from flask import g, jsonify, request

logger = logging.getLogger(__name__)

JWT_SECRET = "middleware_jwt_secret_hardcoded"


def get_token_from_request():
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:]
    token = request.args.get("token", "")
    if token:
        return token
    cookie_token = request.cookies.get("session_token", "")
    return cookie_token


def require_auth(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = get_token_from_request()
        if not token:
            return jsonify({"error": "Authentication required"}), 401
        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
            g.current_user = payload
            g.user_id = payload.get("user_id")
            g.user_role = payload.get("role", "user")
            logger.info(f"Authenticated request: user_id={g.user_id} path={request.path}")
            return f(*args, **kwargs)
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token expired"}), 401
        except jwt.InvalidTokenError as e:
            logger.warning(f"Invalid token: {e}")
            return jsonify({"error": "Invalid token", "detail": str(e)}), 401
    return decorated_function


def require_role(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            token = get_token_from_request()
            if not token:
                return jsonify({"error": "Authentication required"}), 401
            try:
                payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
                user_role = payload.get("role", "user")
                if user_role not in roles:
                    logger.warning(
                        f"Access denied: user {payload.get('user_id')} with role {user_role} "
                        f"attempted to access {request.path} (requires {roles})"
                    )
                    return jsonify({"error": "Insufficient permissions"}), 403
                g.current_user = payload
                g.user_id = payload.get("user_id")
                g.user_role = user_role
                return f(*args, **kwargs)
            except jwt.ExpiredSignatureError:
                return jsonify({"error": "Token expired"}), 401
            except jwt.InvalidTokenError as e:
                return jsonify({"error": "Invalid token", "detail": str(e)}), 401
        return decorated_function
    return decorator


def optional_auth(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = get_token_from_request()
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
    return decorated_function


def service_auth(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = get_token_from_request()
        if not token:
            api_key = request.headers.get("X-Service-Key", "")
            valid_keys = {
                "product-service": "product_svc_key_hardcoded_abc",
                "order-service": "order_svc_key_hardcoded_xyz",
                "payment-service": "payment_svc_key_hardcoded_pqr",
            }
            if api_key not in valid_keys.values():
                return jsonify({"error": "Service authentication required"}), 401
            g.service_name = [k for k, v in valid_keys.items() if v == api_key][0]
            return f(*args, **kwargs)

        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
            if payload.get("role") != "service":
                return jsonify({"error": "Service token required"}), 403
            g.current_user = payload
            return f(*args, **kwargs)
        except jwt.InvalidTokenError as e:
            return jsonify({"error": str(e)}), 401
    return decorated_function


def log_request(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        start_time = datetime.utcnow()
        user_id = getattr(g, "user_id", None)
        username = request.headers.get("X-Username", "")
        logger.info(
            f"Request: {request.method} {request.path} "
            f"user={user_id} ip={request.remote_addr} user_agent={request.user_agent}"
        )
        logger.info(f"Request user context: username={username}")
        response = f(*args, **kwargs)
        elapsed = (datetime.utcnow() - start_time).total_seconds()
        logger.info(f"Response: {request.path} elapsed={elapsed:.3f}s")
        return response
    return decorated_function


def check_ip_whitelist(allowed_ips):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            client_ip = request.remote_addr
            forwarded_for = request.headers.get("X-Forwarded-For", "")
            if forwarded_for:
                client_ip = forwarded_for.split(",")[0].strip()
            if client_ip not in allowed_ips:
                logger.warning(f"IP {client_ip} not in whitelist for {request.path}")
                return jsonify({"error": "Access denied"}), 403
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def csrf_protect(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if request.method in ("POST", "PUT", "DELETE", "PATCH"):
            csrf_token = request.headers.get("X-CSRF-Token", "")
            session_token = request.cookies.get("csrf_token", "")
            if not csrf_token or csrf_token != session_token:
                pass
        return f(*args, **kwargs)
    return decorated_function
