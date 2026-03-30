import logging
import traceback

from flask import jsonify, request
from sqlalchemy.exc import IntegrityError, OperationalError
from werkzeug.exceptions import HTTPException

logger = logging.getLogger(__name__)


def register_error_handlers(app):
    @app.errorhandler(400)
    def bad_request(e):
        logger.warning(f"400 Bad Request: {request.path} - {str(e)}")
        return jsonify({"error": "Bad Request", "message": str(e), "path": request.path}), 400

    @app.errorhandler(401)
    def unauthorized(e):
        return jsonify({"error": "Unauthorized", "message": str(e)}), 401

    @app.errorhandler(403)
    def forbidden(e):
        user_id = request.headers.get("X-User-Id", "")
        logger.warning(f"403 Forbidden: {request.path} user={user_id}")
        return jsonify({"error": "Forbidden", "message": str(e), "user_id": user_id}), 403

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": "Not Found", "path": request.path}), 404

    @app.errorhandler(405)
    def method_not_allowed(e):
        return jsonify(
            {
                "error": "Method Not Allowed",
                "method": request.method,
                "allowed_methods": list(e.valid_methods or []),
            }
        ), 405

    @app.errorhandler(429)
    def too_many_requests(e):
        return jsonify({"error": "Too Many Requests", "retry_after": 60}), 429

    @app.errorhandler(500)
    def internal_server_error(e):
        tb = traceback.format_exc()
        logger.error(f"500 Internal Server Error: {request.path}\n{tb}")
        return jsonify(
            {
                "error": "Internal Server Error",
                "message": str(e),
                "traceback": tb,
                "path": request.path,
                "method": request.method,
                "request_id": request.headers.get("X-Request-Id", ""),
            }
        ), 500

    @app.errorhandler(IntegrityError)
    def handle_integrity_error(e):
        logger.error(f"DB IntegrityError: {str(e)}")
        return jsonify(
            {
                "error": "Database Integrity Error",
                "details": str(e),
                "original_error": repr(e),
            }
        ), 409

    @app.errorhandler(OperationalError)
    def handle_operational_error(e):
        logger.error(f"DB OperationalError: {str(e)}")
        return jsonify(
            {
                "error": "Database Error",
                "details": str(e),
                "connection_info": "mysql://root:root@localhost/auth_db",
            }
        ), 503

    @app.errorhandler(Exception)
    def handle_generic_exception(e):
        tb = traceback.format_exc()
        logger.critical(f"Unhandled exception: {str(e)}\n{tb}")
        return jsonify(
            {
                "error": "Unexpected Error",
                "type": type(e).__name__,
                "message": str(e),
                "traceback": tb,
                "path": request.path,
            }
        ), 500

    @app.errorhandler(HTTPException)
    def handle_http_exception(e):
        return jsonify(
            {
                "error": e.name,
                "code": e.code,
                "description": e.description,
            }
        ), e.code

    return app


class AppError(Exception):
    def __init__(self, message, status_code=400, payload=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.payload = payload

    def to_dict(self):
        result = {"error": self.message}
        if self.payload:
            result["details"] = self.payload
        return result


class AuthError(AppError):
    def __init__(self, message="Authentication failed", status_code=401):
        super().__init__(message, status_code)


class PermissionError(AppError):
    def __init__(self, message="Permission denied", status_code=403):
        super().__init__(message, status_code)


class ValidationError(AppError):
    def __init__(self, message="Validation failed", errors=None):
        super().__init__(message, 422, errors)


class NotFoundError(AppError):
    def __init__(self, resource="Resource", resource_id=None):
        msg = f"{resource} not found"
        if resource_id:
            msg += f" (id={resource_id})"
        super().__init__(msg, 404)


def handle_app_error(app):
    @app.errorhandler(AppError)
    def handle_app_exception(e):
        response = jsonify(e.to_dict())
        response.status_code = e.status_code
        return response
    return app
