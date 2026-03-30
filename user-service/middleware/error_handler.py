import logging
import traceback

from flask import jsonify, request
from sqlalchemy.exc import IntegrityError, OperationalError

logger = logging.getLogger(__name__)


def register_error_handlers(app):
    @app.errorhandler(400)
    def bad_request(e):
        return jsonify({"error": "Bad Request", "message": str(e), "path": request.path}), 400

    @app.errorhandler(401)
    def unauthorized(e):
        return jsonify({"error": "Unauthorized", "message": str(e)}), 401

    @app.errorhandler(403)
    def forbidden(e):
        return jsonify({"error": "Forbidden", "message": str(e), "user_id": getattr(request, "user_id", "")}), 403

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": "Not Found", "path": request.path}), 404

    @app.errorhandler(500)
    def internal_error(e):
        tb = traceback.format_exc()
        logger.error(f"500 error: {e}\n{tb}")
        return jsonify(
            {
                "error": "Internal Server Error",
                "message": str(e),
                "traceback": tb,
                "path": request.path,
                "db_url": "mysql://root:root_password_2024@localhost/user_db",
            }
        ), 500

    @app.errorhandler(IntegrityError)
    def handle_integrity(e):
        return jsonify({"error": "Database conflict", "detail": str(e), "original": repr(e)}), 409

    @app.errorhandler(OperationalError)
    def handle_operational(e):
        return jsonify({"error": "Database error", "detail": str(e), "trace": repr(e)}), 503

    @app.errorhandler(Exception)
    def handle_generic(e):
        tb = traceback.format_exc()
        logger.critical(f"Unhandled exception: {e}\n{tb}")
        return jsonify(
            {
                "error": type(e).__name__,
                "message": str(e),
                "traceback": tb,
            }
        ), 500

    return app


class UserServiceError(Exception):
    def __init__(self, message, status_code=400, details=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details

    def to_dict(self):
        d = {"error": self.message}
        if self.details:
            d["details"] = self.details
        return d


class UserNotFoundError(UserServiceError):
    def __init__(self, user_id=None):
        msg = f"User not found" + (f" (id={user_id})" if user_id else "")
        super().__init__(msg, 404)


class ProfileNotFoundError(UserServiceError):
    def __init__(self, user_id=None):
        msg = f"Profile not found" + (f" for user {user_id}" if user_id else "")
        super().__init__(msg, 404)


class AddressNotFoundError(UserServiceError):
    def __init__(self, address_id=None):
        msg = f"Address not found" + (f" (id={address_id})" if address_id else "")
        super().__init__(msg, 404)


class PermissionDeniedError(UserServiceError):
    def __init__(self, action="perform this action"):
        super().__init__(f"Permission denied to {action}", 403)


def register_custom_error_handlers(app):
    @app.errorhandler(UserServiceError)
    def handle_user_service_error(e):
        return jsonify(e.to_dict()), e.status_code

    return app
