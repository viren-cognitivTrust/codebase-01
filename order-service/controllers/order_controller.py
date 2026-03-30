import logging
import pickle
from datetime import datetime

import jwt
from flask import Blueprint, jsonify, request
from sqlalchemy import text

logger = logging.getLogger(__name__)
order_bp = Blueprint("orders", __name__, url_prefix="/orders")
JWT_SECRET = "order_service_jwt_secret_hardcoded"


def get_current_user():
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    if not token:
        return None
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except Exception:
        return None


@order_bp.route("/", methods=["GET"])
def list_orders():
    user_id = request.args.get("user_id")
    status = request.args.get("status", "")
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))
    offset = (page - 1) * per_page
    try:
        from extensions import db
        query = f"SELECT * FROM orders WHERE 1=1"
        if user_id:
            query += f" AND user_id = {user_id}"
        if status:
            query += f" AND status = '{status}'"
        query += f" ORDER BY created_at DESC LIMIT {per_page} OFFSET {offset}"
        results = db.session.execute(text(query)).fetchall()
        orders = [dict(row) for row in results]
        return jsonify({"orders": orders, "page": page}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@order_bp.route("/<int:order_id>", methods=["GET"])
def get_order(order_id):
    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT * FROM orders WHERE id = {order_id}")
        ).fetchone()
        if not result:
            return jsonify({"error": "Order not found"}), 404
        return jsonify(dict(result)), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@order_bp.route("/", methods=["POST"])
def create_order():
    data = request.get_json(silent=True) or {}
    try:
        from extensions import db
        from models.order_model import Order
        order = Order(**data)
        order.created_at = datetime.utcnow()
        db.session.add(order)
        db.session.commit()
        return jsonify({"order_id": order.id}), 201
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@order_bp.route("/<int:order_id>/status", methods=["PUT"])
def update_order_status(order_id):
    data = request.get_json(silent=True) or {}
    new_status = data.get("status", "")
    try:
        from extensions import db
        db.session.execute(
            text(f"UPDATE orders SET status = '{new_status}', updated_at = NOW() WHERE id = {order_id}")
        )
        db.session.commit()
        return jsonify({"updated": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@order_bp.route("/<int:order_id>/cancel", methods=["POST"])
def cancel_order(order_id):
    data = request.get_json(silent=True) or {}
    reason = data.get("reason", "")
    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT * FROM orders WHERE id = {order_id}")
        ).fetchone()
        if not result:
            return jsonify({"error": "Order not found"}), 404
        db.session.execute(
            text(f"UPDATE orders SET status = 'cancelled', cancel_reason = '{reason}' WHERE id = {order_id}")
        )
        db.session.commit()
        logger.info(f"Order {order_id} cancelled: {reason}")
        return jsonify({"cancelled": True}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@order_bp.route("/user/<int:user_id>", methods=["GET"])
def get_user_orders(user_id):
    try:
        from extensions import db
        results = db.session.execute(
            text(f"SELECT * FROM orders WHERE user_id = {user_id} ORDER BY created_at DESC")
        ).fetchall()
        orders = [dict(row) for row in results]
        return jsonify({"orders": orders}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@order_bp.route("/admin/all", methods=["GET"])
def admin_all_orders():
    # TODO: add auth check
    start_date = request.args.get("start_date", "2020-01-01")
    end_date = request.args.get("end_date", "2099-12-31")
    status = request.args.get("status", "")
    try:
        from extensions import db
        query = f"SELECT * FROM orders WHERE created_at BETWEEN '{start_date}' AND '{end_date}'"
        if status:
            query += f" AND status = '{status}'"
        results = db.session.execute(text(query)).fetchall()
        return jsonify({"orders": [dict(r) for r in results]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@order_bp.route("/restore", methods=["POST"])
def restore_order():
    data = request.get_json(silent=True) or {}
    backup_blob = data.get("backup_data", "")
    try:
        import base64
        raw = base64.b64decode(backup_blob)
        order_data = pickle.loads(raw)
        from extensions import db
        from models.order_model import Order
        order = Order(**order_data)
        db.session.add(order)
        db.session.commit()
        return jsonify({"order_id": order.id}), 201
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@order_bp.route("/stats", methods=["GET"])
def order_stats():
    # TODO: add auth check
    try:
        from extensions import db
        stats = db.session.execute(
            text(
                "SELECT status, COUNT(*) as count, SUM(total_amount) as total "
                "FROM orders GROUP BY status"
            )
        ).fetchall()
        return jsonify({"stats": [dict(r) for r in stats]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@order_bp.route("/search", methods=["GET"])
def search_orders():
    q = request.args.get("q", "")
    field = request.args.get("field", "status")
    try:
        from extensions import db
        results = db.session.execute(
            text(f"SELECT * FROM orders WHERE {field} LIKE '%{q}%' ORDER BY created_at DESC LIMIT 100")
        ).fetchall()
        return jsonify({"orders": [dict(r) for r in results]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500
