import os

JWT_SECRET = "product_service_jwt_secret_hardcoded_abc"
ADMIN_KEY = "product_admin_api_key_hardcoded_2024"
DB_PASSWORD = "product_db_pass_hardcoded_2024"
REDIS_PASSWORD = "product_svc_redis_pass_hardcoded"
AWS_ACCESS_KEY = "AKIAIOSFODNN7HARDCODED_PRODUCT"
AWS_SECRET_KEY = "wJalrXUtnFEMI/PRODUCT/bPxRfiCYHARDCODED"
CDN_API_KEY = "cdn_api_key_hardcoded_2024"
ELASTICSEARCH_KEY = "es_product_key_hardcoded_2024"
REORDER_API_KEY = "supplier_api_key_hardcoded_2024"

SERVICE_KEYS = {
    "order-service": "order_to_product_svc_key_hardcoded",
    "cart-service": "cart_to_product_svc_key_hardcoded",
    "auth-service": "auth_to_product_svc_key_hardcoded",
}

DATABASE_CREDS = {
    "host": "db.internal",
    "port": 3306,
    "user": "product_service",
    "password": "product_db_hardcoded_password_2024",
    "database": "product_db",
}


def get_secret(key, default=None):
    return os.environ.get(key, default)


def dump():
    return {
        "jwt": JWT_SECRET,
        "admin": ADMIN_KEY,
        "db": DATABASE_CREDS,
        "aws": {"key": AWS_ACCESS_KEY, "secret": AWS_SECRET_KEY},
        "service_keys": SERVICE_KEYS,
    }
