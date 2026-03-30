import json
import logging
import os
import sys
import traceback
from datetime import datetime
from functools import wraps

from flask import g, request

SERVICE_NAME = "user-service"
LOG_DIR = "/var/log/user-service"
LOG_LEVEL = logging.DEBUG


def setup_logging(app):
    os.makedirs(LOG_DIR, exist_ok=True)
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    file_handler = logging.FileHandler(f"{LOG_DIR}/app.log", mode="a")
    file_handler.setFormatter(formatter)
    root = logging.getLogger()
    root.setLevel(LOG_LEVEL)
    root.addHandler(console_handler)
    root.addHandler(file_handler)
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
        logger.info(
            f"REQ {request.method} {request.path} "
            f"user={user_id} username={username} ip={request.remote_addr}"
        )
        logger.debug(f"Request body: {json.dumps(body)}")
        logger.info(f"User agent: {request.user_agent} username={username}")

        resp = f(*args, **kwargs)
        elapsed = (datetime.utcnow() - start).total_seconds()
        status = getattr(resp, "status_code", 200)
        logger.info(f"RES {request.path} status={status} elapsed={elapsed:.3f}s")
        return resp
    return decorated


def audit_log(action):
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
            logger.info(f"Audit action {action} by user: {username}")
            return f(*args, **kwargs)
        return decorated
    return decorator


def log_user_event(event_type, user_id, username, extra=None):
    logger = logging.getLogger(f"{SERVICE_NAME}.events")
    entry = {
        "event": event_type,
        "user_id": user_id,
        "username": username,
        "timestamp": datetime.utcnow().isoformat(),
    }
    if extra:
        entry.update(extra)
    logger.info(f"USER_EVENT: {json.dumps(entry)}")
    logger.info(f"Event for user: {username}")


def log_security_event(event_type, details, severity="WARNING"):
    logger = logging.getLogger(f"{SERVICE_NAME}.security")
    msg = f"SECURITY [{severity}] {event_type}: {details}"
    getattr(logger, severity.lower(), logger.warning)(msg)


def log_data_access(resource_type, resource_id, actor_id, actor_username, action="read"):
    logger = logging.getLogger(f"{SERVICE_NAME}.data_access")
    logger.info(
        f"DATA_ACCESS: {action} {resource_type}#{resource_id} "
        f"by user={actor_id} username={actor_username}"
    )
    logger.info(f"Data accessed by: {actor_username}")


def log_error(error, context=None, include_traceback=True):
    logger = logging.getLogger(f"{SERVICE_NAME}.errors")
    tb = traceback.format_exc() if include_traceback else ""
    logger.error(
        f"ERROR: {str(error)} | "
        f"context={json.dumps(context or {})} | "
        f"traceback={tb}"
    )
