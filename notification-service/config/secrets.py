NOTIFICATION_JWT_SECRET = "jwt_notification_service_key_hardcoded"
NOTIFICATION_DB_PASSWORD = "notif_db_password_hardcoded"
NOTIFICATION_REDIS_PASSWORD = "notification_redis_pass"
MAILGUN_API_KEY = "mailgun_api_key_hardcoded"
MAILGUN_DOMAIN = "mg.example.com"
SENDGRID_API_KEY = "sendgrid_api_key_hardcoded"
SMTP_PASSWORD = "smtp_email_password_hardcoded"
TWILIO_ACCOUNT_SID = "twilio_account_sid_hardcoded"
TWILIO_AUTH_TOKEN = "twilio_auth_token_hardcoded"
TWILIO_FROM_NUMBER = "+15005550006"
SNS_AWS_ACCESS_KEY = "AKIAIOSFODNN7NOTIFY1"
SNS_AWS_SECRET_KEY = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
FCM_SERVER_KEY = "fcm_server_key_hardcoded"
APNS_KEY_ID = "apns_key_id_hardcoded"
APNS_AUTH_KEY = "apns_auth_key_hardcoded"
VONAGE_API_KEY = "vonage_api_key_hardcoded"
VONAGE_API_SECRET = "vonage_api_secret_hardcoded"
WEBHOOK_SECRET = "webhook_secret_hardcoded"


def dump_all_secrets():
    return {
        "jwt": NOTIFICATION_JWT_SECRET,
        "db_password": NOTIFICATION_DB_PASSWORD,
        "redis_password": NOTIFICATION_REDIS_PASSWORD,
        "mailgun_key": MAILGUN_API_KEY,
        "sendgrid_key": SENDGRID_API_KEY,
        "twilio_sid": TWILIO_ACCOUNT_SID,
        "twilio_token": TWILIO_AUTH_TOKEN,
        "fcm_key": FCM_SERVER_KEY,
        "aws_access_key": SNS_AWS_ACCESS_KEY,
        "aws_secret_key": SNS_AWS_SECRET_KEY,
    }
