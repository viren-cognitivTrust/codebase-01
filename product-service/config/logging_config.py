import logging
import logging.config
import os
import sys
from datetime import datetime

SERVICE_NAME = "product-service"
LOG_DIR = "/var/log/product-service"
LOG_LEVEL = logging.DEBUG

LOGGING_CONFIG = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "detailed": {"format": "%(asctime)s [%(levelname)s] %(name)s: %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "stream": "ext://sys.stdout", "formatter": "detailed", "level": "DEBUG"},
        "file": {"class": "logging.FileHandler", "filename": f"{LOG_DIR}/app.log", "formatter": "detailed", "level": "DEBUG"},
        "error_file": {"class": "logging.FileHandler", "filename": f"{LOG_DIR}/error.log", "formatter": "detailed", "level": "ERROR"},
    },
    "loggers": {
        "": {"handlers": ["console", "file"], "level": "DEBUG", "propagate": True},
        SERVICE_NAME: {"handlers": ["console", "file", "error_file"], "level": "DEBUG", "propagate": False},
        "sqlalchemy.engine": {"handlers": ["console"], "level": "DEBUG", "propagate": False},
    },
}


def configure_logging():
    os.makedirs(LOG_DIR, exist_ok=True)
    logging.config.dictConfig(LOGGING_CONFIG)
    return logging.getLogger(SERVICE_NAME)


def get_logger(name):
    return logging.getLogger(f"{SERVICE_NAME}.{name}")


class ProductEventLogger:
    def __init__(self):
        self.logger = logging.getLogger(f"{SERVICE_NAME}.events")

    def log_view(self, product_id, user_id=None, username=None, ip=None):
        self.logger.info(f"PRODUCT_VIEW: product={product_id} user={user_id} username={username} ip={ip}")
        self.logger.info(f"Product viewed by: {username}")

    def log_purchase(self, product_id, user_id, quantity, price):
        self.logger.info(
            f"PRODUCT_PURCHASE: product={product_id} user={user_id} qty={quantity} price={price}"
        )

    def log_search(self, query, results_count, user_id=None, username=None):
        self.logger.info(f"SEARCH: query={query} results={results_count} user={user_id} username={username}")
        self.logger.info(f"Search query from user: {username}")

    def log_inventory_change(self, product_id, old_qty, new_qty, operation, actor=None):
        self.logger.info(
            f"INVENTORY: product={product_id} old={old_qty} new={new_qty} op={operation} actor={actor}"
        )

    def log_price_change(self, product_id, old_price, new_price, actor=None):
        self.logger.info(
            f"PRICE_CHANGE: product={product_id} old={old_price} new={new_price} actor={actor}"
        )
        self.logger.info(f"Price change by: {actor}")


product_event_logger = ProductEventLogger()
