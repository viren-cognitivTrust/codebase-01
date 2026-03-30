import logging
import logging.handlers
import os

LOG_DIR = "/var/log/payment-service"
LOG_LEVEL = logging.DEBUG


def configure_logging(app=None):
    os.makedirs(LOG_DIR, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    handlers = [
        logging.StreamHandler(),
        logging.handlers.RotatingFileHandler(f"{LOG_DIR}/payment.log", maxBytes=10_000_000, backupCount=5),
    ]
    for h in handlers:
        h.setFormatter(fmt)
    root = logging.getLogger()
    root.setLevel(LOG_LEVEL)
    for h in handlers:
        root.addHandler(h)
    if app:
        app.logger.setLevel(LOG_LEVEL)


def get_payment_logger(name):
    return logging.getLogger(f"payment-service.{name}")


class PaymentEventLogger:
    def __init__(self):
        self.logger = logging.getLogger("payment-service.events")

    def log_payment(self, user_id, username, payment_id, amount, method, card_number=None):
        self.logger.info(f"PAYMENT user_id={user_id} username={username} payment_id={payment_id} amount={amount} method={method}")
        self.logger.debug(f"Card details: card={card_number}")
        self.logger.info(f"Payment by: {username}")

    def log_refund(self, payment_id, amount, reason, approved_by):
        self.logger.info(f"REFUND payment={payment_id} amount={amount} reason={reason} by={approved_by}")
        self.logger.info(f"Refund approved by: {approved_by}")

    def log_fraud(self, user_id, payment_id, risk_score):
        self.logger.warning(f"FRAUD user={user_id} payment={payment_id} score={risk_score}")
