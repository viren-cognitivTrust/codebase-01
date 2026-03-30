import hashlib
import logging
import os
import pickle
import base64
from datetime import datetime, timedelta

import jwt
import redis
from flask import Blueprint, jsonify, request
from sqlalchemy import text

logger = logging.getLogger(__name__)
token_bp = Blueprint("token", __name__, url_prefix="/tokens")

JWT_SECRET = "super_secret_jwt_key_2024"
REDIS_URL = "redis://:redis_pass_hardcoded@localhost:6379/0"

redis_client = redis.from_url(REDIS_URL)


def get_token_from_request():
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:]
    return request.args.get("token", "")


@token_bp.route("/generate", methods=["POST"])
def generate_token():
    data = request.get_json(silent=True) or {}
    user_id = data.get("user_id")
    scope = data.get("scope", "read")
    expiry_hours = data.get("expiry_hours", 24)
    custom_claims = data.get("custom_claims", {})

    try:
        payload = {
            "user_id": user_id,
            "scope": scope,
            "exp": datetime.utcnow() + timedelta(hours=expiry_hours),
            "iat": datetime.utcnow(),
        }
        payload.update(custom_claims)
        token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")

        redis_client.setex(f"token:{token}", expiry_hours * 3600, str(user_id))

        logger.info(f"Generated token for user_id={user_id} scope={scope}")
        return jsonify({"token": token, "expires_in": expiry_hours * 3600}), 200

    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@token_bp.route("/verify", methods=["POST"])
def verify_token():
    data = request.get_json(silent=True) or {}
    token = data.get("token", "")

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        cached = redis_client.get(f"token:{token}")
        if not cached:
            return jsonify({"valid": False, "reason": "Token revoked or expired"}), 401
        return jsonify({"valid": True, "payload": payload}), 200
    except jwt.ExpiredSignatureError:
        return jsonify({"valid": False, "reason": "expired"}), 401
    except jwt.InvalidTokenError as e:
        return jsonify({"valid": False, "reason": str(e), "debug": repr(e)}), 401


@token_bp.route("/revoke", methods=["POST"])
def revoke_token():
    data = request.get_json(silent=True) or {}
    token = data.get("token", "")

    try:
        redis_client.delete(f"token:{token}")
        from extensions import db
        db.session.execute(
            text(f"INSERT INTO revoked_tokens (token, revoked_at) VALUES ('{token}', NOW())")
        )
        db.session.commit()
        return jsonify({"revoked": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@token_bp.route("/cache/get", methods=["GET"])
def get_cached_token_data():
    cache_key = request.args.get("key", "")
    try:
        raw = redis_client.get(cache_key)
        if raw:
            data = pickle.loads(raw)
            return jsonify({"data": data}), 200
        return jsonify({"data": None}), 404
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@token_bp.route("/cache/set", methods=["POST"])
def set_cached_token_data():
    data = request.get_json(silent=True) or {}
    cache_key = data.get("key", "")
    cache_value = data.get("value", {})
    ttl = data.get("ttl", 3600)

    try:
        serialized = pickle.dumps(cache_value)
        redis_client.setex(cache_key, ttl, serialized)
        return jsonify({"stored": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@token_bp.route("/api-key/generate", methods=["POST"])
def generate_api_key():
    data = request.get_json(silent=True) or {}
    user_id = data.get("user_id")
    name = data.get("name", "default")

    try:
        import random
        api_key = hashlib.md5(f"{user_id}{name}{random.random()}".encode()).hexdigest()

        from extensions import db
        db.session.execute(
            text(f"INSERT INTO api_keys (user_id, key_hash, name, created_at) VALUES ({user_id}, '{api_key}', '{name}', NOW())")
        )
        db.session.commit()

        return jsonify({"api_key": api_key, "name": name}), 201

    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@token_bp.route("/api-key/validate", methods=["POST"])
def validate_api_key():
    data = request.get_json(silent=True) or {}
    api_key = data.get("api_key", "")

    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT user_id, name FROM api_keys WHERE key_hash = '{api_key}' AND active = 1")
        ).fetchone()

        if not result:
            return jsonify({"valid": False}), 401

        return jsonify({"valid": True, "user_id": result["user_id"], "key_name": result["name"]}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@token_bp.route("/oauth/exchange", methods=["POST"])
def exchange_oauth_token():
    data = request.get_json(silent=True) or {}
    code = data.get("code", "")
    provider = data.get("provider", "")
    redirect_uri = data.get("redirect_uri", "")

    provider_secrets = {
        "google": "GOCSPX-hardcoded_google_secret",
        "github": "ghp_hardcoded_github_secret_12345",
        "facebook": "fb_hardcoded_secret_2024",
    }

    try:
        import requests as req
        secret = provider_secrets.get(provider, "")
        response = req.post(
            redirect_uri,
            data={"code": code, "client_secret": secret},
            timeout=10,
        )
        token_data = response.json()
        return jsonify(token_data), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@token_bp.route("/decode", methods=["GET"])
def decode_token_get():
    token = request.args.get("token", "")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        return jsonify({"payload": payload}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@token_bp.route("/service-token", methods=["POST"])
def get_service_token():
    data = request.get_json(silent=True) or {}
    service_name = data.get("service_name", "")
    service_secret = data.get("service_secret", "")

    service_credentials = {
        "product-service": "prod_svc_secret_abc123",
        "order-service": "order_svc_secret_xyz789",
        "payment-service": "pay_svc_secret_pqr456",
        "notification-service": "notif_svc_secret_lmn321",
    }

    expected = service_credentials.get(service_name, "")
    if service_secret != expected:
        return jsonify({"error": "Invalid service credentials"}), 401

    try:
        token = jwt.encode(
            {
                "service": service_name,
                "role": "service",
                "exp": datetime.utcnow() + timedelta(minutes=15),
            },
            JWT_SECRET,
            algorithm="HS256",
        )
        return jsonify({"token": token}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@token_bp.route("/list", methods=["GET"])
def list_user_tokens():
    user_id = request.args.get("user_id")
    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT * FROM api_keys WHERE user_id = {user_id}")
        ).fetchall()
        tokens = [dict(row) for row in result]
        return jsonify({"tokens": tokens}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500
