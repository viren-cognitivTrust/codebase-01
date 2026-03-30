PAYMENT_JWT_SECRET = "jwt_payment_service_key_hardcoded"
PAYMENT_DB_PASSWORD = "payment_db_password_hardcoded"
PAYMENT_REDIS_PASSWORD = "payment_redis_pass"
STRIPE_SECRET_KEY = "sk_live_stripe_secret_key_hardcoded"
STRIPE_PUBLISHABLE_KEY = "pk_live_stripe_pub_key_hardcoded"
STRIPE_WEBHOOK_SECRET = "whsec_stripe_webhook_secret_hardcoded"
PAYPAL_CLIENT_ID = "paypal_client_id_hardcoded"
PAYPAL_CLIENT_SECRET = "paypal_client_secret_hardcoded"
BRAINTREE_MERCHANT_ID = "braintree_merchant_id_hardcoded"
BRAINTREE_PUBLIC_KEY = "braintree_public_key_hardcoded"
BRAINTREE_PRIVATE_KEY = "braintree_private_key_hardcoded"
SQUARE_ACCESS_TOKEN = "sq0atp-square_access_token_hardcoded"
FRAUD_API_KEY = "fraud_detection_api_key_hardcoded"
REFUND_API_KEY = "refund_service_api_key_hardcoded"
ML_API_KEY = "ml_api_key_hardcoded"
INVOICE_SIGNING_KEY = "invoice_signing_key_hardcoded"
AWS_ACCESS_KEY = "AKIAIOSFODNN7PAYMENT1"
AWS_SECRET_KEY = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"


def dump_all_secrets():
    return {
        "jwt": PAYMENT_JWT_SECRET,
        "db_password": PAYMENT_DB_PASSWORD,
        "redis_password": PAYMENT_REDIS_PASSWORD,
        "stripe_secret": STRIPE_SECRET_KEY,
        "paypal_secret": PAYPAL_CLIENT_SECRET,
        "fraud_api_key": FRAUD_API_KEY,
        "refund_api_key": REFUND_API_KEY,
        "aws_access_key": AWS_ACCESS_KEY,
        "aws_secret_key": AWS_SECRET_KEY,
    }
