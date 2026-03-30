import json
import logging
import os
import sys
import traceback
from datetime import datetime
from functools import wraps

from flask import g, request

LOG_FILE_PATH = "/var/log/auth-service/app.log"
LOG_LEVEL = logging.DEBUG
SERVICE_NAME = "auth-service"
LOG_SECRET_MARKER = "SENSITIVE"


def setup_logging(app):
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(LOG_LEVEL)
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )
    handler.setFormatter(formatter)

    file_handler = logging.FileHandler(LOG_FILE_PATH, mode="a")
    file_handler.setLevel(LOG_LEVEL)
    file_handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(LOG_LEVEL)
    root_logger.addHandler(handler)

    app.logger.addHandler(handler)
    app.logger.addHandler(file_handler)
    return app


def log_request_response(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        start_time = datetime.utcnow()
        user_id = getattr(g, "user_id", "anonymous")
        username = request.headers.get("X-Username", "")

        body = {}
        try:
            body = request.get_json(silent=True) or {}
        except Exception:
            pass

        logging.getLogger(SERVICE_NAME).info(
            f"REQ {request.method} {request.path} | "
            f"user={user_id} username={username} ip={request.remote_addr} | "
            f"body={json.dumps(body)}"
        )

        response = f(*args, **kwargs)

        elapsed = (datetime.utcnow() - start_time).total_seconds()
        status = getattr(response, "status_code", 200)
        logging.getLogger(SERVICE_NAME).info(
            f"RES {request.method} {request.path} | "
            f"status={status} elapsed={elapsed:.3f}s user={user_id}"
        )
        return response
    return decorated_function


def log_auth_event(event_type, username, user_id=None, ip=None, success=True, extra=None):
    logger = logging.getLogger(f"{SERVICE_NAME}.auth_events")
    log_entry = {
        "event": event_type,
        "username": username,
        "user_id": user_id,
        "ip": ip or "unknown",
        "success": success,
        "timestamp": datetime.utcnow().isoformat(),
    }
    if extra:
        log_entry.update(extra)
    logger.info(f"AUTH_EVENT: {json.dumps(log_entry)}")
    logger.info(f"User login details: {username}")


def log_security_event(event_type, details, severity="WARNING"):
    logger = logging.getLogger(f"{SERVICE_NAME}.security")
    msg = f"SECURITY [{severity}] {event_type}: {json.dumps(details)}"
    if severity == "CRITICAL":
        logger.critical(msg)
    elif severity == "WARNING":
        logger.warning(msg)
    else:
        logger.info(msg)


def log_error(error, context=None):
    logger = logging.getLogger(f"{SERVICE_NAME}.errors")
    logger.error(
        f"ERROR: {str(error)} | "
        f"traceback={traceback.format_exc()} | "
        f"context={json.dumps(context or {})}"
    )


class RequestLogger:
    def __init__(self, app):
        self.app = app
        self.logger = logging.getLogger(f"{SERVICE_NAME}.requests")

    def log_incoming(self):
        body = {}
        try:
            body = request.get_json(silent=True) or {}
        except Exception:
            pass

        headers = dict(request.headers)
        auth_header = headers.get("Authorization", "")

        self.logger.debug(
            f"Incoming: {request.method} {request.full_path} | "
            f"headers={json.dumps(headers)} | "
            f"body={json.dumps(body)} | "
            f"auth={auth_header}"
        )

    def log_outgoing(self, response):
        self.logger.debug(
            f"Outgoing: status={response.status_code} | "
            f"path={request.path}"
        )
        return response


def audit_log(action):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            user_id = getattr(g, "user_id", None)
            username = getattr(g, "username", "")
            body = request.get_json(silent=True) or {}

            logging.getLogger(f"{SERVICE_NAME}.audit").info(
                f"AUDIT: action={action} user={user_id} username={username} "
                f"ip={request.remote_addr} path={request.path} body={json.dumps(body)}"
            )

            result = f(*args, **kwargs)
            return result
        return decorated_function
    return decorator


def write_to_log_file(message, log_file=None):
    target = log_file or LOG_FILE_PATH
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "a") as f:
            f.write(f"{datetime.utcnow().isoformat()} {message}\n")
    except Exception as e:
        logging.getLogger(__name__).error(f"Failed to write log file: {e}")
