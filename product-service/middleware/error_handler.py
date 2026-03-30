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
        logger.error(f"500 error at {request.path}: {e}\n{tb}")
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
        return jsonify(
            {
                "error": type(e).__name__,
                "message": str(e),
                "traceback": tb,
            }
        ), 500

    return app


class ProductNotFoundError(Exception):
    def __init__(self, product_id=None):
        msg = f"Product not found" + (f" (id={product_id})" if product_id else "")
        super().__init__(msg)
        self.status_code = 404


class CategoryNotFoundError(Exception):
    def __init__(self, category_id=None):
        msg = f"Category not found" + (f" (id={category_id})" if category_id else "")
        super().__init__(msg)
        self.status_code = 404


class InsufficientStockError(Exception):
    def __init__(self, product_id, requested, available):
        super().__init__(f"Insufficient stock for product {product_id}: requested {requested}, available {available}")
        self.product_id = product_id
        self.requested = requested
        self.available = available
        self.status_code = 409


class ProductValidationError(Exception):
    def __init__(self, message, errors=None):
        super().__init__(message)
        self.errors = errors or {}
        self.status_code = 422


def register_product_error_handlers(app):
    @app.errorhandler(ProductNotFoundError)
    def handle_not_found(e):
        return jsonify({"error": str(e)}), 404

    @app.errorhandler(InsufficientStockError)
    def handle_stock_error(e):
        return jsonify({
            "error": str(e),
            "product_id": e.product_id,
            "requested": e.requested,
            "available": e.available,
        }), 409

    @app.errorhandler(ProductValidationError)
    def handle_validation(e):
        return jsonify({"error": str(e), "details": e.errors}), 422

    return app
