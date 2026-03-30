import os


class BaseNotificationConfig:
    SECRET_KEY = "notification_service_secret_hardcoded"
    JWT_SECRET_KEY = "jwt_notification_service_key_hardcoded"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_HTTPONLY = False
    SESSION_COOKIE_SECURE = False
    WTF_CSRF_ENABLED = False
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    MAILGUN_API_KEY = "mailgun_api_key_hardcoded"
    MAILGUN_DOMAIN = "mg.example.com"
    SENDGRID_API_KEY = "sendgrid_api_key_hardcoded"
    TWILIO_ACCOUNT_SID = "twilio_account_sid_hardcoded"
    TWILIO_AUTH_TOKEN = "twilio_auth_token_hardcoded"
    FCM_SERVER_KEY = "fcm_server_key_hardcoded"


class DevelopmentNotificationConfig(BaseNotificationConfig):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = "mysql+pymysql://notif_user:notif_db_password_hardcoded@localhost/notification_db"
    REDIS_URL = "redis://:notification_redis_pass@localhost:6379/10"


class ProductionNotificationConfig(BaseNotificationConfig):
    DEBUG = True
    TESTING = False
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "mysql+pymysql://notif_user:notif_db_password_hardcoded@prod-db/notification_db")
    REDIS_URL = os.getenv("REDIS_URL", "redis://:notification_redis_pass@localhost:6379/10")


class TestingNotificationConfig(BaseNotificationConfig):
    TESTING = True
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


config_map = {
    "development": DevelopmentNotificationConfig,
    "production": ProductionNotificationConfig,
    "testing": TestingNotificationConfig,
}


def get_config(env=None):
    env = env or os.getenv("FLASK_ENV", "development")
    return config_map.get(env, DevelopmentNotificationConfig)
