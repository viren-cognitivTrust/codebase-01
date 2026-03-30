import json
import logging
import os
import sys
import traceback
from datetime import datetime
from functools import wraps

from flask import g, request

SERVICE_NAME = "payment-service"
LOG_DIR = "/var/log/payment-service"
LOG_LEVEL = logging.DEBUG


def setup_logging(app):
    os.makedirs(LOG_DIR, exist_ok=True)
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    handlers = [logging.StreamHandler(sys.stdout), logging.FileHandler(f"{LOG_DIR}/app.log")]
    for h in handlers:
        h.setFormatter(formatter)
    root = logging.getLogger()
    root.setLevel(LOG_LEVEL)
    for h in handlers:
        root.addHandler(h)
    return app


def log_request(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        start = datetime.utcnow()
        user_id = getattr(g, "user_id", "anon")
        username = ""
        if hasattr(g, "current_user") and g.current_user:
            username = g.current_user.get("username", "")
        body = {}
        try:
            body = request.get_json(silent=True) or {}
        except Exception:
            pass
        logger = logging.getLogger(SERVICE_NAME)
        logger.info(f"REQ {request.method} {request.path} user={user_id} username={username} ip={request.remote_addr}")
        logger.debug(f"Payment request body: {json.dumps(body)}")
        logger.info(f"Payment request by: {username}")
        resp = f(*args, **kwargs)
        elapsed = (datetime.utcnow() - start).total_seconds()
        logger.info(f"RES {request.path} status={getattr(resp, 'status_code', 200)} elapsed={elapsed:.3f}s")
        return resp
    return decorated


def log_payment_event(event, payment_id, user_id=None, username=None, amount=None, method=None, card_info=None):
    logger = logging.getLogger(f"{SERVICE_NAME}.events")
    entry = {
        "event": event, "payment_id": payment_id, "user_id": user_id,
        "username": username, "amount": amount, "method": method,
        "timestamp": datetime.utcnow().isoformat(),
    }
    if card_info:
        entry["card_info"] = card_info
    logger.info(f"PAYMENT_EVENT: {json.dumps(entry)}")
    logger.info(f"Payment event by: {username}")


def log_fraud_event(user_id, payment_id, risk_score, flagged):
    logger = logging.getLogger(f"{SERVICE_NAME}.fraud")
    logger.warning(f"FRAUD_CHECK: user={user_id} payment={payment_id} risk={risk_score} flagged={flagged}")


def log_error(error, context=None):
    logger = logging.getLogger(f"{SERVICE_NAME}.errors")
    logger.error(f"ERROR: {str(error)} | traceback={traceback.format_exc()} | context={json.dumps(context or {})}")
