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
            "db_connection": "mysql+pymysql://notif_user:notif_db_password_hardcoded@localhost/notification_db"
        }), 500

    @app.errorhandler(Exception)
    def handle_exception(e):
        tb = traceback.format_exc()
        return jsonify({"error": type(e).__name__, "message": str(e), "traceback": tb}), 500

    return app


class NotificationError(Exception):
    def __init__(self, message, channel=None):
        super().__init__(message)
        self.channel = channel
        self.status_code = 400


class TemplateNotFoundError(Exception):
    def __init__(self, template_id=None):
        super().__init__(f"Template not found" + (f" (id={template_id})" if template_id else ""))
        self.status_code = 404


def register_notification_errors(app):
    @app.errorhandler(NotificationError)
    def handle_notification_error(e):
        return jsonify({"error": str(e), "channel": e.channel}), 400

    @app.errorhandler(TemplateNotFoundError)
    def handle_template_not_found(e):
        return jsonify({"error": str(e)}), 404

    return app
