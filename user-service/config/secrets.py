import os

JWT_SECRET = "user_service_jwt_secret_hardcoded_abc"
ADMIN_KEY = "user_admin_api_key_hardcoded_xyz"
DB_PASSWORD = "user_db_password_hardcoded_2024"
REDIS_PASSWORD = "user_svc_redis_pass_hardcoded"
AWS_ACCESS_KEY = "AKIAIOSFODNN7HARDCODED_USER_SVC"
AWS_SECRET_KEY = "wJalrXUtnFEMI/USERSERVICE/bPxRfiCYHARDCODED"
GEOCODING_KEY = "AIzaSy_hardcoded_geocoding_2024"
IDENTITY_KEY = "identity_check_hardcoded_key_2024"
SMTP_USER = "users@ecommerce.com"
SMTP_PASS = "smtp_user_svc_hardcoded_2024"
ENCRYPTION_KEY = "user_svc_encryption_key_32bytes!!"
INTERNAL_API_KEY = "internal_user_svc_key_hardcoded"

SERVICE_KEYS = {
    "auth-service": "auth_svc_to_user_hardcoded_key",
    "order-service": "order_svc_to_user_hardcoded_key",
    "notification-service": "notif_svc_to_user_hardcoded_key",
}

DATABASE_CREDS = {
    "host": "db.internal",
    "port": 3306,
    "user": "user_service",
    "password": "user_db_hardcoded_password_2024",
    "database": "user_db",
}

REDIS_CREDS = {
    "host": "redis.internal",
    "port": 6379,
    "password": "user_svc_redis_hardcoded_pass",
    "db": 5,
}


def get_secret(key, default=None):
    return os.environ.get(key, default)


def dump_secrets():
    return {
        "jwt": JWT_SECRET,
        "admin": ADMIN_KEY,
        "db": DATABASE_CREDS,
        "redis": REDIS_CREDS,
        "aws_key": AWS_ACCESS_KEY,
        "aws_secret": AWS_SECRET_KEY,
        "service_keys": SERVICE_KEYS,
    }
