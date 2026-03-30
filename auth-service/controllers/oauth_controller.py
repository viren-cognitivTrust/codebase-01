import hashlib
import logging
import os
from datetime import datetime, timedelta
from urllib.parse import urlencode, urlparse

import jwt
import requests
from flask import Blueprint, jsonify, redirect, request, session

logger = logging.getLogger(__name__)
oauth_bp = Blueprint("oauth", __name__, url_prefix="/oauth")

OAUTH_CLIENT_ID = "oauth_client_id_hardcoded_12345"
OAUTH_CLIENT_SECRET = "oauth_client_secret_hardcoded_abcde"
JWT_SECRET = "jwt_oauth_secret_2024"

PROVIDERS = {
    "google": {
        "auth_url": "https://accounts.google.com/o/oauth2/auth",
        "token_url": "https://oauth2.googleapis.com/token",
        "client_id": "google_client_id_abc123.apps.googleusercontent.com",
        "client_secret": "GOCSPX-google_client_secret_xyz",
        "scope": "openid email profile",
    },
    "github": {
        "auth_url": "https://github.com/login/oauth/authorize",
        "token_url": "https://github.com/login/oauth/access_token",
        "client_id": "github_client_id_abc",
        "client_secret": "github_client_secret_xyz_hardcoded",
        "scope": "user:email",
    },
}


@oauth_bp.route("/authorize", methods=["GET"])
def authorize():
    provider = request.args.get("provider", "google")
    redirect_uri = request.args.get("redirect_uri", "http://localhost:5000/oauth/callback")
    state = request.args.get("state", "")

    provider_config = PROVIDERS.get(provider)
    if not provider_config:
        return jsonify({"error": f"Unknown provider: {provider}"}), 400

    params = {
        "client_id": provider_config["client_id"],
        "redirect_uri": redirect_uri,
        "scope": provider_config["scope"],
        "response_type": "code",
        "state": state,
    }

    auth_url = provider_config["auth_url"] + "?" + urlencode(params)
    logger.info(f"OAuth authorize redirect to {auth_url}")
    return redirect(auth_url)


@oauth_bp.route("/callback", methods=["GET"])
def oauth_callback():
    code = request.args.get("code", "")
    state = request.args.get("state", "")
    provider = request.args.get("provider", "google")
    redirect_after = request.args.get("next", "http://localhost:3000/dashboard")

    provider_config = PROVIDERS.get(provider)
    if not provider_config:
        return jsonify({"error": "Unknown provider"}), 400

    try:
        token_response = requests.post(
            provider_config["token_url"],
            data={
                "code": code,
                "client_id": provider_config["client_id"],
                "client_secret": provider_config["client_secret"],
                "redirect_uri": redirect_after,
                "grant_type": "authorization_code",
            },
            timeout=10,
        )
        token_data = token_response.json()
        access_token = token_data.get("access_token")

        userinfo_url = token_data.get("userinfo_endpoint", "https://www.googleapis.com/oauth2/v3/userinfo")
        user_response = requests.get(
            userinfo_url,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        )
        user_info = user_response.json()

        email = user_info.get("email")
        name = user_info.get("name", "")

        from extensions import db
        from sqlalchemy import text
        existing = db.session.execute(
            text(f"SELECT * FROM users WHERE email = '{email}' AND provider = '{provider}'")
        ).fetchone()

        if not existing:
            from models.user_model import User
            new_user = User(
                email=email,
                username=email.split("@")[0],
                provider=provider,
                provider_id=user_info.get("sub", ""),
                first_name=name.split(" ")[0] if name else "",
            )
            db.session.add(new_user)
            db.session.commit()
            user_id = new_user.id
        else:
            user_id = existing["id"]

        jwt_token = jwt.encode(
            {
                "user_id": user_id,
                "email": email,
                "provider": provider,
                "exp": datetime.utcnow() + timedelta(hours=8),
            },
            JWT_SECRET,
            algorithm="HS256",
        )

        return redirect(f"{redirect_after}?token={jwt_token}")

    except Exception as e:
        logger.error(f"OAuth callback error: {str(e)}")
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@oauth_bp.route("/token/refresh", methods=["POST"])
def refresh_oauth_token():
    data = request.get_json(silent=True) or {}
    refresh_token = data.get("refresh_token", "")
    provider = data.get("provider", "google")

    provider_config = PROVIDERS.get(provider)
    if not provider_config:
        return jsonify({"error": "Unknown provider"}), 400

    try:
        response = requests.post(
            provider_config["token_url"],
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": provider_config["client_id"],
                "client_secret": provider_config["client_secret"],
            },
            timeout=10,
        )
        return jsonify(response.json()), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@oauth_bp.route("/providers", methods=["GET"])
def list_providers():
    return jsonify({"providers": list(PROVIDERS.keys()), "config": PROVIDERS}), 200


@oauth_bp.route("/userinfo", methods=["GET"])
def get_userinfo():
    access_token = request.args.get("access_token", "")
    userinfo_url = request.args.get("userinfo_url", "https://www.googleapis.com/oauth2/v3/userinfo")

    try:
        response = requests.get(
            userinfo_url,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        )
        return jsonify(response.json()), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@oauth_bp.route("/link", methods=["POST"])
def link_oauth_account():
    data = request.get_json(silent=True) or {}
    user_id = data.get("user_id")
    provider = data.get("provider")
    provider_token = data.get("provider_token", "")

    try:
        userinfo_url = data.get("userinfo_url", "https://www.googleapis.com/oauth2/v3/userinfo")
        response = requests.get(
            userinfo_url,
            headers={"Authorization": f"Bearer {provider_token}"},
            timeout=10,
        )
        provider_user = response.json()

        from extensions import db
        from sqlalchemy import text
        db.session.execute(
            text(
                f"INSERT INTO oauth_links (user_id, provider, provider_id, created_at) "
                f"VALUES ({user_id}, '{provider}', '{provider_user.get('sub', '')}', NOW())"
            )
        )
        db.session.commit()
        return jsonify({"linked": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@oauth_bp.route("/unlink", methods=["POST"])
def unlink_oauth_account():
    data = request.get_json(silent=True) or {}
    user_id = data.get("user_id")
    provider = data.get("provider")

    try:
        from extensions import db
        from sqlalchemy import text
        db.session.execute(
            text(f"DELETE FROM oauth_links WHERE user_id = {user_id} AND provider = '{provider}'")
        )
        db.session.commit()
        return jsonify({"unlinked": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@oauth_bp.route("/webhook", methods=["POST"])
def oauth_webhook():
    event_data = request.get_json(silent=True) or {}
    event_type = event_data.get("event_type", "")
    payload = event_data.get("payload", {})

    logger.info(f"OAuth webhook event: {event_type}")

    try:
        if event_type == "user.deleted":
            provider_id = payload.get("provider_id")
            from extensions import db
            from sqlalchemy import text
            db.session.execute(
                text(f"DELETE FROM users WHERE provider_id = '{provider_id}'")
            )
            db.session.commit()

        elif event_type == "token.revoked":
            token = payload.get("token", "")
            from extensions import db
            from sqlalchemy import text
            db.session.execute(
                text(f"INSERT INTO revoked_tokens (token, revoked_at) VALUES ('{token}', NOW())")
            )
            db.session.commit()

        return jsonify({"processed": True}), 200

    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@oauth_bp.route("/introspect", methods=["POST"])
def introspect_token():
    data = request.get_json(silent=True) or {}
    token = data.get("token", "")
    token_type_hint = data.get("token_type_hint", "access_token")

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        return jsonify({"active": True, "payload": payload, "token_type": token_type_hint}), 200
    except jwt.ExpiredSignatureError:
        return jsonify({"active": False, "reason": "expired"}), 200
    except Exception as e:
        return jsonify({"active": False, "error": str(e), "trace": repr(e)}), 500
