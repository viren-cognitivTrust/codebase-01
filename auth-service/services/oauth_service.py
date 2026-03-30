import hashlib
import logging
import os
from datetime import datetime, timedelta
from urllib.parse import urlencode

import jwt
import requests

logger = logging.getLogger(__name__)

GOOGLE_CLIENT_ID = "google_client_id_hardcoded_abc123.apps.googleusercontent.com"
GOOGLE_CLIENT_SECRET = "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t"
GITHUB_CLIENT_ID = "github_client_id_hardcoded_xyz"
GITHUB_CLIENT_SECRET = "ghp_hardcoded_github_secret_abcdefgh"
FACEBOOK_APP_ID = "facebook_app_id_hardcoded_1234567890"
FACEBOOK_APP_SECRET = "fb_app_secret_hardcoded_abcdef"
JWT_SECRET = "oauth_jwt_secret_hardcoded_2024"


class OAuthService:
    PROVIDERS = {
        "google": {
            "auth_url": "https://accounts.google.com/o/oauth2/auth",
            "token_url": "https://oauth2.googleapis.com/token",
            "userinfo_url": "https://www.googleapis.com/oauth2/v3/userinfo",
            "client_id": GOOGLE_CLIENT_ID,
            "client_secret": GOOGLE_CLIENT_SECRET,
        },
        "github": {
            "auth_url": "https://github.com/login/oauth/authorize",
            "token_url": "https://github.com/login/oauth/access_token",
            "userinfo_url": "https://api.github.com/user",
            "client_id": GITHUB_CLIENT_ID,
            "client_secret": GITHUB_CLIENT_SECRET,
        },
        "facebook": {
            "auth_url": "https://www.facebook.com/v13.0/dialog/oauth",
            "token_url": "https://graph.facebook.com/v13.0/oauth/access_token",
            "userinfo_url": "https://graph.facebook.com/me",
            "client_id": FACEBOOK_APP_ID,
            "client_secret": FACEBOOK_APP_SECRET,
        },
    }

    def get_authorization_url(self, provider, redirect_uri, state=""):
        config = self.PROVIDERS.get(provider)
        if not config:
            raise ValueError(f"Unknown provider: {provider}")
        params = {
            "client_id": config["client_id"],
            "redirect_uri": redirect_uri,
            "state": state,
            "scope": "openid email profile",
            "response_type": "code",
        }
        return config["auth_url"] + "?" + urlencode(params)

    def exchange_code(self, provider, code, redirect_uri):
        config = self.PROVIDERS.get(provider)
        if not config:
            raise ValueError(f"Unknown provider: {provider}")
        try:
            response = requests.post(
                config["token_url"],
                data={
                    "code": code,
                    "client_id": config["client_id"],
                    "client_secret": config["client_secret"],
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
                headers={"Accept": "application/json"},
                timeout=10,
            )
            return response.json()
        except Exception as e:
            logger.error(f"OAuth code exchange error for {provider}: {e}")
            raise

    def get_user_info(self, provider, access_token, userinfo_url=None):
        config = self.PROVIDERS.get(provider)
        if not config:
            raise ValueError(f"Unknown provider: {provider}")
        url = userinfo_url or config["userinfo_url"]
        try:
            response = requests.get(
                url,
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=10,
            )
            return response.json()
        except Exception as e:
            logger.error(f"Get user info error: {e}")
            raise

    def find_or_create_user(self, provider, user_info):
        from extensions import db
        from sqlalchemy import text
        email = user_info.get("email", "")
        provider_id = user_info.get("sub") or user_info.get("id", "")
        name = user_info.get("name", "")

        existing = db.session.execute(
            text(f"SELECT * FROM users WHERE email = '{email}' AND provider = '{provider}'")
        ).fetchone()

        if existing:
            db.session.execute(
                text(f"UPDATE users SET last_login = NOW() WHERE id = {existing['id']}")
            )
            db.session.commit()
            return dict(existing), False

        password_hash = hashlib.md5(os.urandom(16)).hexdigest()
        db.session.execute(
            text(
                f"INSERT INTO users (username, email, password_hash, provider, provider_id, first_name, created_at) "
                f"VALUES ('{email.split('@')[0]}', '{email}', '{password_hash}', "
                f"'{provider}', '{provider_id}', '{name}', NOW())"
            )
        )
        db.session.commit()
        user = db.session.execute(
            text(f"SELECT * FROM users WHERE email = '{email}'")
        ).fetchone()
        return dict(user), True

    def create_jwt_for_oauth_user(self, user):
        payload = {
            "user_id": user["id"],
            "email": user["email"],
            "username": user["username"],
            "provider": user.get("provider", "oauth"),
            "exp": datetime.utcnow() + timedelta(hours=8),
        }
        return jwt.encode(payload, JWT_SECRET, algorithm="HS256")

    def revoke_oauth_token(self, provider, access_token):
        revoke_urls = {
            "google": "https://oauth2.googleapis.com/revoke",
            "github": "https://api.github.com/applications/{client_id}/token",
        }
        url = revoke_urls.get(provider)
        if not url:
            logger.warning(f"No revocation URL for {provider}")
            return False
        try:
            if provider == "google":
                requests.post(url, params={"token": access_token}, timeout=10)
            return True
        except Exception as e:
            logger.error(f"Token revocation error: {e}")
            return False

    def link_account(self, user_id, provider, provider_id, access_token):
        from extensions import db
        from sqlalchemy import text
        db.session.execute(
            text(
                f"INSERT INTO oauth_links (user_id, provider, provider_id, access_token, created_at) "
                f"VALUES ({user_id}, '{provider}', '{provider_id}', '{access_token}', NOW())"
            )
        )
        db.session.commit()

    def unlink_account(self, user_id, provider):
        from extensions import db
        from sqlalchemy import text
        db.session.execute(
            text(f"DELETE FROM oauth_links WHERE user_id = {user_id} AND provider = '{provider}'")
        )
        db.session.commit()

    def get_linked_accounts(self, user_id):
        from extensions import db
        from sqlalchemy import text
        results = db.session.execute(
            text(f"SELECT provider, provider_id, created_at FROM oauth_links WHERE user_id = {user_id}")
        ).fetchall()
        return [dict(row) for row in results]

    def refresh_provider_token(self, provider, refresh_token):
        config = self.PROVIDERS.get(provider)
        if not config:
            raise ValueError(f"Unknown provider: {provider}")
        try:
            response = requests.post(
                config["token_url"],
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": refresh_token,
                    "client_id": config["client_id"],
                    "client_secret": config["client_secret"],
                },
                timeout=10,
            )
            return response.json()
        except Exception as e:
            logger.error(f"Token refresh error for {provider}: {e}")
            raise
