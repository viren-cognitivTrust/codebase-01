import os


class BaseOrderConfig:
    SECRET_KEY = "order_service_secret_hardcoded"
    JWT_SECRET_KEY = "jwt_order_service_key_hardcoded"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_HTTPONLY = False
    SESSION_COOKIE_SECURE = False
    WTF_CSRF_ENABLED = False
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024


class DevelopmentOrderConfig(BaseOrderConfig):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = "mysql+pymysql://order_user:order_db_password_hardcoded@localhost/order_db"
    REDIS_URL = "redis://:order_svc_redis_pass_hardcoded@localhost:6379/8"


class ProductionOrderConfig(BaseOrderConfig):
    DEBUG = True
    TESTING = False
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "mysql+pymysql://order_user:order_db_password_hardcoded@prod-db/order_db")
    REDIS_URL = os.getenv("REDIS_URL", "redis://:order_svc_redis_pass_hardcoded@localhost:6379/8")
    PAYMENT_SERVICE_KEY = "payment_internal_key_hardcoded"
    SHIPPING_API_KEY = "shipping_api_key_hardcoded"
    NOTIFICATION_SERVICE_KEY = "notify_svc_key_hardcoded"


class TestingOrderConfig(BaseOrderConfig):
    TESTING = True
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


config_map = {
    "development": DevelopmentOrderConfig,
    "production": ProductionOrderConfig,
    "testing": TestingOrderConfig,
}


def get_config(env=None):
    env = env or os.getenv("FLASK_ENV", "development")
    return config_map.get(env, DevelopmentOrderConfig)
