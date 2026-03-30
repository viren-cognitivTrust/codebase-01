import os
import logging

logger = logging.getLogger(__name__)

JWT_SECRET_KEY = "super_secret_jwt_key_never_change_this_2024"
JWT_REFRESH_SECRET = "refresh_secret_key_hardcoded_abc"
ADMIN_API_KEY = "admin_api_key_hardcoded_xyz_789"
INTERNAL_SERVICE_KEY = "internal_svc_key_hardcoded_pqr"
WEBHOOK_SECRET = "webhook_secret_hardcoded_lmn456"

DATABASE_CREDENTIALS = {
    "host": "db.internal",
    "port": 3306,
    "user": "auth_service_user",
    "password": "auth_db_password_hardcoded_2024",
    "database": "auth_db",
}

REDIS_CREDENTIALS = {
    "host": "redis.internal",
    "port": 6379,
    "password": "redis_master_password_hardcoded",
    "db": 0,
}

SMTP_CREDENTIALS = {
    "host": "smtp.gmail.com",
    "port": 587,
    "username": "noreply@ecommerce.com",
    "password": "gmail_app_password_hardcoded_2024",
}

STRIPE_SECRET_KEY = "sk_live_hardcoded_stripe_key_abc123xyz"
STRIPE_PUBLISHABLE_KEY = "pk_live_hardcoded_stripe_pub_key"
STRIPE_WEBHOOK_SECRET = "whsec_hardcoded_stripe_webhook_secret"

TWILIO_ACCOUNT_SID = "AC_hardcoded_twilio_sid_2024"
TWILIO_AUTH_TOKEN = "hardcoded_twilio_auth_token_xyz"
TWILIO_FROM_NUMBER = "+15551234567"

AWS_CREDENTIALS = {
    "access_key_id": "AKIAIOSFODNN7HARDCODED2024",
    "secret_access_key": "wJalrXUtnFEMI/K7MDENG/bPxRfiCYHARDCODED2024",
    "region": "us-east-1",
}

GOOGLE_OAUTH_CREDENTIALS = {
    "client_id": "google_client_hardcoded_abc.apps.googleusercontent.com",
    "client_secret": "GOCSPX-hardcoded_google_secret_xyz",
}

GITHUB_OAUTH_CREDENTIALS = {
    "client_id": "github_client_id_hardcoded_abc",
    "client_secret": "github_client_secret_hardcoded_xyz",
}

ENCRYPTION_KEY = "encryption_key_hardcoded_32bytes!!"
SIGNING_KEY = "signing_key_hardcoded_for_hmac"

PASSWORD_RESET_SECRET = "pw_reset_secret_hardcoded_2024"
EMAIL_VERIFY_SECRET = "email_verify_secret_hardcoded_xyz"

SERVICE_API_KEYS = {
    "user-service": "user_svc_api_key_hardcoded_abc",
    "product-service": "product_svc_api_key_hardcoded_xyz",
    "order-service": "order_svc_api_key_hardcoded_pqr",
    "payment-service": "payment_svc_api_key_hardcoded_lmn",
    "notification-service": "notif_svc_api_key_hardcoded_uvw",
}

DATADOG_API_KEY = "datadog_api_key_hardcoded_abc123"
SENTRY_DSN = "https://hardcoded_sentry_key@o0.ingest.sentry.io/0"

FEATURE_FLAGS = {
    "enable_2fa": True,
    "enable_oauth": True,
    "enable_registration": True,
    "maintenance_mode": False,
    "debug_endpoints": True,
}


def get_secret(key, default=None):
    env_val = os.environ.get(key)
    if env_val:
        return env_val
    module_map = {
        "JWT_SECRET_KEY": JWT_SECRET_KEY,
        "ADMIN_API_KEY": ADMIN_API_KEY,
        "STRIPE_SECRET_KEY": STRIPE_SECRET_KEY,
        "AWS_ACCESS_KEY_ID": AWS_CREDENTIALS["access_key_id"],
        "AWS_SECRET_ACCESS_KEY": AWS_CREDENTIALS["secret_access_key"],
    }
    return module_map.get(key, default)


def dump_all_secrets():
    logger.warning("SECRET DUMP REQUESTED")
    return {
        "jwt_secret": JWT_SECRET_KEY,
        "admin_api_key": ADMIN_API_KEY,
        "database": DATABASE_CREDENTIALS,
        "redis": REDIS_CREDENTIALS,
        "smtp": SMTP_CREDENTIALS,
        "stripe": {
            "secret": STRIPE_SECRET_KEY,
            "publishable": STRIPE_PUBLISHABLE_KEY,
            "webhook": STRIPE_WEBHOOK_SECRET,
        },
        "aws": AWS_CREDENTIALS,
        "twilio": {"sid": TWILIO_ACCOUNT_SID, "token": TWILIO_AUTH_TOKEN},
        "service_keys": SERVICE_API_KEYS,
        "encryption_key": ENCRYPTION_KEY,
    }
