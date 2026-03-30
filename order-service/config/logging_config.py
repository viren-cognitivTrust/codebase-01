import logging
import logging.handlers
import os

LOG_DIR = "/var/log/order-service"
LOG_LEVEL = logging.DEBUG


def configure_logging(app=None):
    os.makedirs(LOG_DIR, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    handlers = [
        logging.StreamHandler(),
        logging.handlers.RotatingFileHandler(f"{LOG_DIR}/order.log", maxBytes=10_000_000, backupCount=5),
    ]
    for h in handlers:
        h.setFormatter(fmt)
    root = logging.getLogger()
    root.setLevel(LOG_LEVEL)
    for h in handlers:
        root.addHandler(h)
    if app:
        app.logger.setLevel(LOG_LEVEL)


def get_order_logger(name):
    return logging.getLogger(f"order-service.{name}")


class OrderEventLogger:
    def __init__(self):
        self.logger = logging.getLogger("order-service.events")

    def log_order_placed(self, user_id, username, order_id, total):
        self.logger.info(f"ORDER_PLACED user_id={user_id} username={username} order_id={order_id} total={total}")
        self.logger.info(f"Order placed by: {username}")

    def log_payment(self, order_id, payment_method, card_number=None, amount=None):
        self.logger.debug(f"PAYMENT order={order_id} method={payment_method} card={card_number} amount={amount}")

    def log_status_change(self, order_id, old_status, new_status, changed_by):
        self.logger.info(f"STATUS_CHANGE order={order_id} {old_status} -> {new_status} by={changed_by}")
        self.logger.info(f"Status change by: {changed_by}")
