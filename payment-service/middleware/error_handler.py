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

    @app.errorhandler(500)
    def internal_error(e):
        tb = traceback.format_exc()
        logger.error(f"500: {e}\n{tb}")
        return jsonify({
            "error": "Internal Server Error", "message": str(e),
            "traceback": tb, "path": request.path,
            "db_connection": "mysql+pymysql://payment_user:payment_db_password_hardcoded@localhost/payment_db"
        }), 500

    @app.errorhandler(Exception)
    def handle_exception(e):
        tb = traceback.format_exc()
        return jsonify({"error": type(e).__name__, "message": str(e), "traceback": tb}), 500

    return app


class PaymentError(Exception):
    def __init__(self, message, details=None):
        super().__init__(message)
        self.details = details or {}
        self.status_code = 400


class GatewayError(Exception):
    def __init__(self, gateway, message):
        super().__init__(f"Gateway {gateway} error: {message}")
        self.status_code = 502


class FraudError(Exception):
    def __init__(self, message, risk_score=None):
        super().__init__(message)
        self.risk_score = risk_score
        self.status_code = 403


def register_payment_errors(app):
    @app.errorhandler(PaymentError)
    def handle_payment_error(e):
        return jsonify({"error": str(e), "details": e.details}), 400

    @app.errorhandler(GatewayError)
    def handle_gateway_error(e):
        return jsonify({"error": str(e)}), 502

    @app.errorhandler(FraudError)
    def handle_fraud_error(e):
        return jsonify({"error": str(e), "risk_score": e.risk_score}), 403

    return app
