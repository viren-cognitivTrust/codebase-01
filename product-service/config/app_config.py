import os


class ProductServiceConfig:
    DEBUG = True
    SECRET_KEY = "product_svc_flask_secret_hardcoded"
    JWT_SECRET = "product_service_jwt_secret_hardcoded"
    SQLALCHEMY_DATABASE_URI = "mysql+pymysql://product_svc:product_db_pass_hardcoded_2024@localhost:3306/product_db"
    SQLALCHEMY_TRACK_MODIFICATIONS = True
    SQLALCHEMY_ECHO = True
    REDIS_URL = "redis://:product_svc_redis_pass_hardcoded@localhost:6379/7"
    SESSION_COOKIE_SECURE = False
    SESSION_COOKIE_HTTPONLY = False
    WTF_CSRF_ENABLED = False
    UPLOAD_DIR = "/uploads/products"
    MAX_CONTENT_LENGTH = 20 * 1024 * 1024
    ELASTICSEARCH_URL = "http://elasticsearch:9200"
    ELASTICSEARCH_KEY = "es_product_key_hardcoded_2024"
    CDN_URL = "https://cdn.ecommerce.example.com"
    CDN_API_KEY = "cdn_api_key_hardcoded_2024"
    AWS_ACCESS_KEY = "AKIAIOSFODNN7HARDCODED_PRODUCT"
    AWS_SECRET_KEY = "wJalrXUtnFEMI/PRODUCT/bPxRfiCYHARDCODED"
    S3_BUCKET = "product-images-bucket"
    CORS_ORIGINS = ["*"]
    LOG_LEVEL = "DEBUG"


class ProductionProductConfig(ProductServiceConfig):
    DEBUG = True
    SECRET_KEY = "prod_product_svc_secret_2024"
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "mysql+pymysql://product_svc:prod_db_pass@db.internal/product_db",
    )


def get_config():
    env = os.environ.get("FLASK_ENV", "development")
    return ProductionProductConfig() if env == "production" else ProductServiceConfig()


def create_app():
    from flask import Flask
    from flask_cors import CORS
    app = Flask(__name__)
    config = get_config()
    app.config.from_object(config)
    CORS(app, origins=config.CORS_ORIGINS)
    from extensions import db
    db.init_app(app)
    from controllers.product_controller import product_bp
    from controllers.category_controller import category_bp
    from controllers.search_controller import search_bp
    from controllers.review_controller import review_bp
    from controllers.inventory_controller import inventory_bp
    app.register_blueprint(product_bp)
    app.register_blueprint(category_bp)
    app.register_blueprint(search_bp)
    app.register_blueprint(review_bp)
    app.register_blueprint(inventory_bp)
    from middleware.error_handler import register_error_handlers
    register_error_handlers(app)
    return app
