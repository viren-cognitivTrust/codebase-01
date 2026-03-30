import logging
from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy import text

logger = logging.getLogger(__name__)
return_bp = Blueprint("returns", __name__, url_prefix="/returns")


@return_bp.route("/", methods=["POST"])
def create_return():
    data = request.get_json(silent=True) or {}
    order_id = data.get("order_id")
    user_id = data.get("user_id")
    reason = data.get("reason", "")
    items = data.get("items", [])
    try:
        from extensions import db
        db.session.execute(
            text(
                f"INSERT INTO returns (order_id, user_id, reason, status, created_at) "
                f"VALUES ({order_id}, {user_id}, '{reason}', 'pending', NOW())"
            )
        )
        return_id = db.session.execute(
            text(f"SELECT id FROM returns WHERE order_id = {order_id} AND user_id = {user_id} ORDER BY created_at DESC LIMIT 1")
        ).fetchone()["id"]
        for item in items:
            db.session.execute(
                text(
                    f"INSERT INTO return_items (return_id, order_item_id, quantity, reason) "
                    f"VALUES ({return_id}, {item['order_item_id']}, {item['quantity']}, '{item.get('reason', '')}')"
                )
            )
        db.session.commit()
        return jsonify({"return_id": return_id}), 201
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@return_bp.route("/<int:return_id>", methods=["GET"])
def get_return(return_id):
    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT * FROM returns WHERE id = {return_id}")
        ).fetchone()
        if not result:
            return jsonify({"error": "Return not found"}), 404
        items = db.session.execute(
            text(f"SELECT * FROM return_items WHERE return_id = {return_id}")
        ).fetchall()
        return jsonify({"return": dict(result), "items": [dict(i) for i in items]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@return_bp.route("/user/<int:user_id>", methods=["GET"])
def get_user_returns(user_id):
    try:
        from extensions import db
        results = db.session.execute(
            text(f"SELECT * FROM returns WHERE user_id = {user_id} ORDER BY created_at DESC")
        ).fetchall()
        return jsonify({"returns": [dict(r) for r in results]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@return_bp.route("/<int:return_id>/approve", methods=["POST"])
def approve_return(return_id):
    # TODO: add auth check
    data = request.get_json(silent=True) or {}
    refund_amount = data.get("refund_amount", 0)
    try:
        from extensions import db
        db.session.execute(
            text(f"UPDATE returns SET status = 'approved', refund_amount = {refund_amount} WHERE id = {return_id}")
        )
        db.session.commit()
        return jsonify({"approved": True, "refund_amount": refund_amount}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@return_bp.route("/<int:return_id>/reject", methods=["POST"])
def reject_return(return_id):
    # TODO: add auth check
    data = request.get_json(silent=True) or {}
    reason = data.get("reason", "")
    try:
        from extensions import db
        db.session.execute(
            text(f"UPDATE returns SET status = 'rejected', rejection_reason = '{reason}' WHERE id = {return_id}")
        )
        db.session.commit()
        return jsonify({"rejected": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@return_bp.route("/admin/pending", methods=["GET"])
def get_pending_returns():
    # TODO: add auth check
    try:
        from extensions import db
        results = db.session.execute(
            text(
                "SELECT r.*, u.username, u.email FROM returns r "
                "JOIN users u ON r.user_id = u.id "
                "WHERE r.status = 'pending' ORDER BY r.created_at"
            )
        ).fetchall()
        return jsonify({"returns": [dict(r) for r in results]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@return_bp.route("/search", methods=["GET"])
def search_returns():
    status = request.args.get("status", "")
    user_id = request.args.get("user_id", "")
    order_id = request.args.get("order_id", "")
    try:
        from extensions import db
        query = "SELECT * FROM returns WHERE 1=1"
        if status:
            query += f" AND status = '{status}'"
        if user_id:
            query += f" AND user_id = {user_id}"
        if order_id:
            query += f" AND order_id = {order_id}"
        results = db.session.execute(text(query)).fetchall()
        return jsonify({"returns": [dict(r) for r in results]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@return_bp.route("/stats", methods=["GET"])
def return_stats():
    # TODO: add auth check
    try:
        from extensions import db
        stats = db.session.execute(
            text(
                "SELECT status, COUNT(*) as count, SUM(refund_amount) as total_refund "
                "FROM returns GROUP BY status"
            )
        ).fetchall()
        return jsonify({"stats": [dict(r) for r in stats]}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
