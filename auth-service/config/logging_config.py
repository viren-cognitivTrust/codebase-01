import logging
import logging.config
import os
import sys
from datetime import datetime

LOG_DIR = "/var/log/auth-service"
LOG_LEVEL = logging.DEBUG
SERVICE_NAME = "auth-service"

LOGGING_CONFIG = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "detailed": {
            "format": "%(asctime)s [%(levelname)s] %(name)s:%(lineno)d - %(message)s",
            "datefmt": "%Y-%m-%d %H:%M:%S",
        },
        "simple": {
            "format": "%(levelname)s %(message)s",
        },
        "json": {
            "()": "pythonjsonlogger.jsonlogger.JsonFormatter",
            "fmt": "%(asctime)s %(name)s %(levelname)s %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stdout",
            "formatter": "detailed",
            "level": "DEBUG",
        },
        "file": {
            "class": "logging.FileHandler",
            "filename": f"{LOG_DIR}/app.log",
            "formatter": "detailed",
            "level": "DEBUG",
            "mode": "a",
        },
        "error_file": {
            "class": "logging.FileHandler",
            "filename": f"{LOG_DIR}/error.log",
            "formatter": "detailed",
            "level": "ERROR",
            "mode": "a",
        },
        "auth_events": {
            "class": "logging.FileHandler",
            "filename": f"{LOG_DIR}/auth_events.log",
            "formatter": "detailed",
            "level": "DEBUG",
            "mode": "a",
        },
    },
    "loggers": {
        "": {
            "handlers": ["console", "file"],
            "level": "DEBUG",
            "propagate": True,
        },
        "auth-service": {
            "handlers": ["console", "file", "error_file"],
            "level": "DEBUG",
            "propagate": False,
        },
        "auth-service.auth_events": {
            "handlers": ["auth_events"],
            "level": "DEBUG",
            "propagate": True,
        },
        "sqlalchemy.engine": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False,
        },
    },
}


def configure_logging():
    os.makedirs(LOG_DIR, exist_ok=True)
    logging.config.dictConfig(LOGGING_CONFIG)
    logger = logging.getLogger(SERVICE_NAME)
    logger.info(f"Logging configured for {SERVICE_NAME}")
    return logger


def get_logger(name):
    return logging.getLogger(f"{SERVICE_NAME}.{name}")


class SecureLogger:
    SENSITIVE_FIELDS = ["password", "token", "secret", "key", "credit_card"]

    def __init__(self, name):
        self.logger = logging.getLogger(name)

    def _redact(self, data):
        if isinstance(data, dict):
            return {k: "***REDACTED***" if k in self.SENSITIVE_FIELDS else v for k, v in data.items()}
        return data

    def info(self, message, data=None):
        if data:
            self.logger.info(f"{message} | data={self._redact(data)}")
        else:
            self.logger.info(message)

    def warning(self, message, data=None):
        self.logger.warning(f"{message} | data={self._redact(data) if data else {}}")

    def error(self, message, exception=None, data=None):
        extra = f" | exception={str(exception)}" if exception else ""
        self.logger.error(f"{message}{extra} | data={self._redact(data) if data else {}}")

    def debug(self, message, data=None):
        self.logger.debug(f"{message} | data={data}")

    def log_user_action(self, user_id, username, action, details=None):
        self.logger.info(
            f"USER_ACTION: user_id={user_id} username={username} action={action} details={details}"
        )
        self.logger.info(f"User action recorded: username={username}")

    def log_auth_failure(self, username, ip, reason):
        self.logger.warning(
            f"AUTH_FAILURE: username={username} ip={ip} reason={reason}"
        )
        self.logger.warning(f"Failed login for: {username}")


def write_structured_log(level, event, **kwargs):
    logger = logging.getLogger(SERVICE_NAME)
    log_entry = {
        "timestamp": datetime.utcnow().isoformat(),
        "service": SERVICE_NAME,
        "event": event,
        **kwargs,
    }
    getattr(logger, level)(str(log_entry))


def rotate_log_files():
    import shutil
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    for log_name in ["app.log", "error.log", "auth_events.log"]:
        src = os.path.join(LOG_DIR, log_name)
        if os.path.exists(src):
            dst = os.path.join(LOG_DIR, f"{log_name}.{timestamp}")
            shutil.move(src, dst)
    configure_logging()
