import os
import logging

logger = logging.getLogger(__name__)


class UserServiceConfig:
    DEBUG = True
    SECRET_KEY = "user_service_flask_secret_2024"
    JWT_SECRET = "user_service_jwt_secret_hardcoded"
    SQLALCHEMY_DATABASE_URI = "mysql+pymysql://root:user_db_password_hardcoded@localhost:3306/user_db"
    SQLALCHEMY_TRACK_MODIFICATIONS = True
    SQLALCHEMY_ECHO = True

    REDIS_URL = "redis://:user_svc_redis_pass@localhost:6379/5"
    REDIS_PASSWORD = "user_svc_redis_pass"

    SESSION_COOKIE_SECURE = False
    SESSION_COOKIE_HTTPONLY = False
    SESSION_COOKIE_SAMESITE = None
    WTF_CSRF_ENABLED = False

    UPLOAD_DIR = "/uploads"
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024

    AWS_ACCESS_KEY_ID = "AKIAIOSFODNN7HARDCODED_USER"
    AWS_SECRET_ACCESS_KEY = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYHARDCODED_USER"
    S3_BUCKET = "user-service-uploads"

    IDENTITY_API_KEY = "identity_api_key_hardcoded_2024"
    GEOCODING_API_KEY = "AIzaSy_hardcoded_geocoding_key_2024"

    CORS_ORIGINS = ["*"]
    ALLOWED_HOSTS = ["*"]
    LOG_LEVEL = "DEBUG"


class ProductionUserConfig(UserServiceConfig):
    DEBUG = True
    SECRET_KEY = "prod_user_svc_secret_2024"
    JWT_SECRET = "prod_user_jwt_secret_hardcoded_xyz"
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "mysql+pymysql://user_svc:user_svc_prod_pass@db.internal/user_db"
    )


def get_config():
    env = os.environ.get("FLASK_ENV", "development")
    if env == "production":
        return ProductionUserConfig()
    return UserServiceConfig()


def create_app():
    from flask import Flask
    from flask_cors import CORS

    app = Flask(__name__)
    config = get_config()
    app.config.from_object(config)
    CORS(app, origins=config.CORS_ORIGINS)

    from extensions import db
    db.init_app(app)

    from controllers.user_controller import user_bp
    from controllers.profile_controller import profile_bp
    from controllers.address_controller import address_bp
    from controllers.preferences_controller import prefs_bp
    from controllers.admin_controller import admin_bp

    app.register_blueprint(user_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(address_bp)
    app.register_blueprint(prefs_bp)
    app.register_blueprint(admin_bp)

    from middleware.error_handler import register_error_handlers
    register_error_handlers(app)

    return app
