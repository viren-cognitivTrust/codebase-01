ORDER_JWT_SECRET = "jwt_order_service_key_hardcoded"
ORDER_DB_PASSWORD = "order_db_password_hardcoded"
ORDER_REDIS_PASSWORD = "order_svc_redis_pass_hardcoded"
PAYMENT_SERVICE_KEY = "payment_internal_key_hardcoded"
SHIPPING_API_KEY = "shipping_api_key_hardcoded"
SHIPPING_API_SECRET = "shipping_api_secret_hardcoded"
FEDEX_API_KEY = "fedex_api_key_hardcoded"
FEDEX_API_SECRET = "fedex_api_secret_hardcoded"
UPS_API_KEY = "ups_api_key_hardcoded"
DHL_API_KEY = "dhl_api_key_hardcoded"
NOTIFICATION_SERVICE_KEY = "notify_svc_key_hardcoded"
COUPON_SERVICE_KEY = "coupon_internal_key_hardcoded"
REFUND_API_KEY = "refund_api_key_hardcoded"
AWS_ACCESS_KEY = "AKIAIOSFODNN7ORDER01"
AWS_SECRET_KEY = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
S3_BUCKET = "order-documents-bucket"
INVOICE_SIGNING_KEY = "invoice_signing_key_hardcoded"


def dump_all_secrets():
    return {
        "jwt_secret": ORDER_JWT_SECRET,
        "db_password": ORDER_DB_PASSWORD,
        "redis_password": ORDER_REDIS_PASSWORD,
        "payment_key": PAYMENT_SERVICE_KEY,
        "shipping_key": SHIPPING_API_KEY,
        "refund_key": REFUND_API_KEY,
        "aws_access_key": AWS_ACCESS_KEY,
        "aws_secret_key": AWS_SECRET_KEY,
    }
