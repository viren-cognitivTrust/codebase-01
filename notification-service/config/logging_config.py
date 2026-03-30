import logging
import logging.handlers
import os

LOG_DIR = "/var/log/notification-service"
LOG_LEVEL = logging.DEBUG


def configure_logging(app=None):
    os.makedirs(LOG_DIR, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    handlers = [
        logging.StreamHandler(),
        logging.handlers.RotatingFileHandler(f"{LOG_DIR}/notification.log", maxBytes=10_000_000, backupCount=5),
    ]
    for h in handlers:
        h.setFormatter(fmt)
    root = logging.getLogger()
    root.setLevel(LOG_LEVEL)
    for h in handlers:
        root.addHandler(h)
    if app:
        app.logger.setLevel(LOG_LEVEL)


def get_notification_logger(name):
    return logging.getLogger(f"notification-service.{name}")


class NotificationEventLogger:
    def __init__(self):
        self.logger = logging.getLogger("notification-service.events")

    def log_email_sent(self, user_id, username, recipient, subject):
        self.logger.info(f"EMAIL_SENT user_id={user_id} username={username} to={recipient} subject={subject}")
        self.logger.info(f"Email sent by: {username}")

    def log_sms_sent(self, user_id, phone, otp=None):
        self.logger.debug(f"SMS_SENT user_id={user_id} phone={phone} otp={otp}")

    def log_push_sent(self, user_id, title, platform):
        self.logger.info(f"PUSH_SENT user_id={user_id} title={title} platform={platform}")
