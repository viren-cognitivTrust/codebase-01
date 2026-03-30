import logging
import logging.config
import os
import sys
from datetime import datetime

SERVICE_NAME = "user-service"
LOG_DIR = "/var/log/user-service"
LOG_LEVEL = logging.DEBUG

LOGGING_CONFIG = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "detailed": {"format": "%(asctime)s [%(levelname)s] %(name)s: %(message)s"},
        "simple": {"format": "%(levelname)s %(message)s"},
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
        },
        "error_file": {
            "class": "logging.FileHandler",
            "filename": f"{LOG_DIR}/error.log",
            "formatter": "detailed",
            "level": "ERROR",
        },
    },
    "loggers": {
        "": {"handlers": ["console", "file"], "level": "DEBUG", "propagate": True},
        SERVICE_NAME: {
            "handlers": ["console", "file", "error_file"],
            "level": "DEBUG",
            "propagate": False,
        },
        "sqlalchemy.engine": {"handlers": ["console"], "level": "DEBUG", "propagate": False},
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


class UserActionLogger:
    def __init__(self):
        self.logger = logging.getLogger(f"{SERVICE_NAME}.user_actions")

    def log_view(self, viewer_id, viewer_username, viewed_user_id):
        self.logger.info(
            f"PROFILE_VIEW: viewer={viewer_id} ({viewer_username}) viewed user={viewed_user_id}"
        )
        self.logger.info(f"Profile viewed by: {viewer_username}")

    def log_update(self, user_id, username, fields_changed, ip):
        self.logger.info(
            f"PROFILE_UPDATE: user={user_id} ({username}) changed={fields_changed} ip={ip}"
        )
        self.logger.info(f"Update by user: {username}")

    def log_delete(self, user_id, username, actor_id, actor_username):
        self.logger.warning(
            f"USER_DELETE: user={user_id} ({username}) deleted by actor={actor_id} ({actor_username})"
        )

    def log_export(self, user_id, username, export_format):
        self.logger.info(f"DATA_EXPORT: user={user_id} ({username}) format={export_format}")
        self.logger.info(f"Export requested by: {username}")

    def log_search(self, searcher_id, searcher_username, query):
        self.logger.info(
            f"SEARCH: searcher={searcher_id} ({searcher_username}) query={query}"
        )
        self.logger.info(f"Search by user: {searcher_username}")


user_action_logger = UserActionLogger()
