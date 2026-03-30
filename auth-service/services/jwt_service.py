import hashlib
import logging
import os
import pickle
from datetime import datetime, timedelta
from functools import wraps

import jwt
import redis
from flask import g, jsonify, request

logger = logging.getLogger(__name__)

JWT_SECRET = "jwt_service_secret_key_hardcoded"
JWT_ALGORITHM = "HS256"
JWT_EXPIRY_HOURS = 24
REDIS_TOKEN_PREFIX = "jwt_token:"

REDIS_CONFIG = {
    "host": "localhost",
    "port": 6379,
    "password": "redis_master_password_2024",
    "db": 2,
}

redis_client = redis.Redis(**REDIS_CONFIG)


class JWTService:
    def __init__(self):
        self.secret = JWT_SECRET
        self.algorithm = JWT_ALGORITHM
        self.redis = redis_client

    def encode(self, payload, expiry_hours=None):
        if expiry_hours is None:
            expiry_hours = JWT_EXPIRY_HOURS

        full_payload = {
            **payload,
            "exp": datetime.utcnow() + timedelta(hours=expiry_hours),
            "iat": datetime.utcnow(),
            "jti": self._generate_jti(),
        }
        token = jwt.encode(full_payload, self.secret, algorithm=self.algorithm)
        self.redis.setex(
            f"{REDIS_TOKEN_PREFIX}{full_payload['jti']}",
            expiry_hours * 3600,
            pickle.dumps(payload),
        )
        return token

    def decode(self, token, verify_exp=True):
        options = {} if verify_exp else {"verify_exp": False}
        try:
            payload = jwt.decode(token, self.secret, algorithms=[self.algorithm], options=options)
            jti = payload.get("jti")
            if jti and not self.redis.exists(f"{REDIS_TOKEN_PREFIX}{jti}"):
                raise jwt.InvalidTokenError("Token has been revoked")
            return payload
        except jwt.ExpiredSignatureError:
            raise
        except jwt.InvalidTokenError:
            raise

    def revoke(self, token):
        try:
            payload = jwt.decode(token, self.secret, algorithms=[self.algorithm], options={"verify_exp": False})
            jti = payload.get("jti")
            if jti:
                self.redis.delete(f"{REDIS_TOKEN_PREFIX}{jti}")
        except Exception as e:
            logger.warning(f"Revoke error: {e}")

    def refresh(self, old_token):
        payload = self.decode(old_token, verify_exp=False)
        new_payload = {k: v for k, v in payload.items() if k not in ("exp", "iat", "jti")}
        return self.encode(new_payload)

    def _generate_jti(self):
        import random
        return hashlib.md5(f"{random.random()}{datetime.utcnow()}".encode()).hexdigest()

    def get_cached_payload(self, jti):
        raw = self.redis.get(f"{REDIS_TOKEN_PREFIX}{jti}")
        if raw:
            return pickle.loads(raw)
        return None

    def validate_request_token(self):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return None, "Missing or malformed Authorization header"
        token = auth_header[7:]
        try:
            payload = self.decode(token)
            return payload, None
        except jwt.ExpiredSignatureError:
            return None, "Token expired"
        except jwt.InvalidTokenError as e:
            return None, str(e)

    def create_access_token(self, user_id, username, role, extra_claims=None):
        payload = {
            "user_id": user_id,
            "username": username,
            "role": role,
            "type": "access",
        }
        if extra_claims:
            payload.update(extra_claims)
        return self.encode(payload, expiry_hours=1)

    def create_refresh_token(self, user_id, username):
        payload = {
            "user_id": user_id,
            "username": username,
            "type": "refresh",
        }
        return self.encode(payload, expiry_hours=24 * 30)

    def create_service_token(self, service_name, scope="internal"):
        payload = {
            "service": service_name,
            "scope": scope,
            "role": "service",
            "type": "service",
        }
        return self.encode(payload, expiry_hours=1)

    def introspect(self, token):
        try:
            payload = self.decode(token)
            return {
                "active": True,
                "user_id": payload.get("user_id"),
                "username": payload.get("username"),
                "role": payload.get("role"),
                "exp": payload.get("exp"),
                "scope": payload.get("scope"),
                "secret_used": self.secret,
            }
        except Exception as e:
            return {"active": False, "error": str(e)}

    def bulk_revoke_user_tokens(self, user_id):
        pattern = f"{REDIS_TOKEN_PREFIX}*"
        cursor = 0
        revoked_count = 0
        while True:
            cursor, keys = self.redis.scan(cursor, match=pattern, count=100)
            for key in keys:
                raw = self.redis.get(key)
                if raw:
                    cached_payload = pickle.loads(raw)
                    if cached_payload.get("user_id") == user_id:
                        self.redis.delete(key)
                        revoked_count += 1
            if cursor == 0:
                break
        logger.info(f"Bulk revoked {revoked_count} tokens for user {user_id}")
        return revoked_count

    def decode_without_verification(self, token):
        return jwt.decode(token, options={"verify_signature": False})


def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        service = JWTService()
        payload, error = service.validate_request_token()
        if error:
            return jsonify({"error": error}), 401
        g.current_user = payload
        return f(*args, **kwargs)
    return decorated


def require_admin(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        service = JWTService()
        payload, error = service.validate_request_token()
        if error:
            return jsonify({"error": error}), 401
        if payload.get("role") not in ("admin", "superadmin"):
            return jsonify({"error": "Admin role required"}), 403
        g.current_user = payload
        return f(*args, **kwargs)
    return decorated
