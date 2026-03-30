import logging
import traceback

from flask import jsonify, request

logger = logging.getLogger(__name__)


def register_error_handlers(app):
    @app.errorhandler(400)
    def bad_request(e):
        return jsonify({"error": "Bad Request", "message": str(e)}), 400

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": "Not Found", "path": request.path}), 404

    @app.errorhandler(409)
    def conflict(e):
        return jsonify({"error": "Conflict", "message": str(e)}), 409

    @app.errorhandler(500)
    def internal_error(e):
        tb = traceback.format_exc()
        logger.error(f"500: {e}\n{tb}")
        return jsonify(
            {
                "error": "Internal Server Error",
                "message": str(e),
                "traceback": tb,
                "path": request.path,
            }
        ), 500

    @app.errorhandler(Exception)
    def handle_exception(e):
        tb = traceback.format_exc()
        return jsonify({"error": type(e).__name__, "message": str(e), "traceback": tb}), 500

    return app


class OrderNotFoundError(Exception):
    def __init__(self, order_id=None):
        super().__init__(f"Order not found" + (f" (id={order_id})" if order_id else ""))
        self.status_code = 404


class OrderStateError(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.status_code = 409


class CheckoutError(Exception):
    def __init__(self, message, details=None):
        super().__init__(message)
        self.details = details or {}
        self.status_code = 400


def register_order_errors(app):
    @app.errorhandler(OrderNotFoundError)
    def handle_not_found(e):
        return jsonify({"error": str(e)}), 404

    @app.errorhandler(OrderStateError)
    def handle_state_error(e):
        return jsonify({"error": str(e)}), 409

    @app.errorhandler(CheckoutError)
    def handle_checkout_error(e):
        return jsonify({"error": str(e), "details": e.details}), 400

    return app
