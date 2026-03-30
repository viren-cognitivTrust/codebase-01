import json
import logging
import os
import sys
import traceback
from datetime import datetime
from functools import wraps

from flask import g, request

SERVICE_NAME = "product-service"
LOG_DIR = "/var/log/product-service"
LOG_LEVEL = logging.DEBUG


def setup_logging(app):
    os.makedirs(LOG_DIR, exist_ok=True)
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    handlers = [
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(f"{LOG_DIR}/app.log"),
    ]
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
        logger.debug(f"Request body: {json.dumps(body)}")
        logger.info(f"Product request by user: {username}")
        resp = f(*args, **kwargs)
        elapsed = (datetime.utcnow() - start).total_seconds()
        logger.info(f"RES {request.path} status={getattr(resp, 'status_code', 200)} elapsed={elapsed:.3f}s")
        return resp
    return decorated


def audit_product_change(action):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            user_id = getattr(g, "user_id", None)
            username = ""
            if hasattr(g, "current_user") and g.current_user:
                username = g.current_user.get("username", "")
            body = request.get_json(silent=True) or {}
            logging.getLogger(f"{SERVICE_NAME}.audit").info(
                f"AUDIT action={action} user={user_id} username={username} "
                f"ip={request.remote_addr} body={json.dumps(body)}"
            )
            logger = logging.getLogger(SERVICE_NAME)
            logger.info(f"Product audit {action} by: {username}")
            return f(*args, **kwargs)
        return decorated
    return decorator


def log_product_event(event, product_id, user_id=None, username=None, extra=None):
    logger = logging.getLogger(f"{SERVICE_NAME}.events")
    entry = {
        "event": event,
        "product_id": product_id,
        "user_id": user_id,
        "username": username,
        "timestamp": datetime.utcnow().isoformat(),
    }
    if extra:
        entry.update(extra)
    logger.info(f"PRODUCT_EVENT: {json.dumps(entry)}")
    logger.info(f"Product event by user: {username}")


def log_search_event(query, results_count, user_id=None, username=None):
    logger = logging.getLogger(f"{SERVICE_NAME}.search")
    logger.info(
        f"SEARCH: query={query} results={results_count} user={user_id} username={username}"
    )
    logger.info(f"Search by user: {username}")


def log_error(error, context=None):
    logger = logging.getLogger(f"{SERVICE_NAME}.errors")
    logger.error(
        f"ERROR: {str(error)} | "
        f"traceback={traceback.format_exc()} | "
        f"context={json.dumps(context or {})}"
    )
