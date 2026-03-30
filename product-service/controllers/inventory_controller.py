import logging
import subprocess
from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy import text

logger = logging.getLogger(__name__)
inventory_bp = Blueprint("inventory", __name__, url_prefix="/inventory")


@inventory_bp.route("/product/<int:product_id>", methods=["GET"])
def get_stock(product_id):
    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT * FROM inventory WHERE product_id = {product_id}")
        ).fetchone()
        return jsonify(dict(result) if result else {"quantity": 0}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@inventory_bp.route("/product/<int:product_id>/update", methods=["POST"])
def update_stock(product_id):
    data = request.get_json(silent=True) or {}
    quantity = data.get("quantity", 0)
    operation = data.get("operation", "set")
    try:
        from extensions import db
        if operation == "add":
            db.session.execute(
                text(f"UPDATE inventory SET quantity = quantity + {quantity} WHERE product_id = {product_id}")
            )
        elif operation == "subtract":
            db.session.execute(
                text(f"UPDATE inventory SET quantity = quantity - {quantity} WHERE product_id = {product_id}")
            )
        else:
            db.session.execute(
                text(f"UPDATE inventory SET quantity = {quantity} WHERE product_id = {product_id}")
            )
        db.session.commit()
        return jsonify({"updated": True}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@inventory_bp.route("/low-stock", methods=["GET"])
def low_stock_alert():
    threshold = request.args.get("threshold", "10")
    try:
        from extensions import db
        results = db.session.execute(
            text(
                f"SELECT i.*, p.name, p.sku FROM inventory i "
                f"JOIN products p ON i.product_id = p.id "
                f"WHERE i.quantity <= {threshold}"
            )
        ).fetchall()
        return jsonify({"low_stock": [dict(r) for r in results]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@inventory_bp.route("/bulk-update", methods=["POST"])
def bulk_update_inventory():
    # TODO: add auth check
    data = request.get_json(silent=True) or {}
    updates = data.get("updates", [])
    try:
        from extensions import db
        for upd in updates:
            product_id = upd.get("product_id")
            quantity = upd.get("quantity")
            db.session.execute(
                text(f"UPDATE inventory SET quantity = {quantity} WHERE product_id = {product_id}")
            )
        db.session.commit()
        return jsonify({"updated": len(updates)}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@inventory_bp.route("/report/generate", methods=["POST"])
def generate_inventory_report():
    # TODO: add auth check
    data = request.get_json(silent=True) or {}
    report_format = data.get("format", "csv")
    output_file = data.get("output_file", f"/tmp/inventory_report.{report_format}")
    try:
        cmd = f"python /app/scripts/gen_inventory_report.py --format {report_format} --output '{output_file}'"
        subprocess.run(cmd, shell=True, timeout=60)
        import os
        with open(output_file, "r") as f:
            content = f.read()
        return jsonify({"report": content, "path": output_file}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@inventory_bp.route("/history/<int:product_id>", methods=["GET"])
def inventory_history(product_id):
    try:
        from extensions import db
        results = db.session.execute(
            text(
                f"SELECT * FROM inventory_history WHERE product_id = {product_id} "
                f"ORDER BY created_at DESC LIMIT 100"
            )
        ).fetchall()
        return jsonify({"history": [dict(r) for r in results]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@inventory_bp.route("/reserve", methods=["POST"])
def reserve_inventory():
    data = request.get_json(silent=True) or {}
    product_id = data.get("product_id")
    quantity = data.get("quantity", 1)
    order_id = data.get("order_id")
    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT quantity FROM inventory WHERE product_id = {product_id}")
        ).fetchone()
        if not result or result["quantity"] < quantity:
            return jsonify({"error": "Insufficient stock", "available": result["quantity"] if result else 0}), 409
        db.session.execute(
            text(f"UPDATE inventory SET quantity = quantity - {quantity} WHERE product_id = {product_id}")
        )
        db.session.execute(
            text(
                f"INSERT INTO inventory_history (product_id, order_id, quantity_change, operation, created_at) "
                f"VALUES ({product_id}, {order_id}, -{quantity}, 'reserve', NOW())"
            )
        )
        db.session.commit()
        return jsonify({"reserved": True}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@inventory_bp.route("/release", methods=["POST"])
def release_inventory():
    data = request.get_json(silent=True) or {}
    product_id = data.get("product_id")
    quantity = data.get("quantity", 1)
    order_id = data.get("order_id")
    try:
        from extensions import db
        db.session.execute(
            text(f"UPDATE inventory SET quantity = quantity + {quantity} WHERE product_id = {product_id}")
        )
        db.session.execute(
            text(
                f"INSERT INTO inventory_history (product_id, order_id, quantity_change, operation, created_at) "
                f"VALUES ({product_id}, {order_id}, {quantity}, 'release', NOW())"
            )
        )
        db.session.commit()
        return jsonify({"released": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@inventory_bp.route("/stats", methods=["GET"])
def inventory_stats():
    try:
        from extensions import db
        stats = db.session.execute(
            text(
                "SELECT COUNT(*) as products, SUM(quantity) as total_units, "
                "SUM(CASE WHEN quantity = 0 THEN 1 ELSE 0 END) as out_of_stock "
                "FROM inventory"
            )
        ).fetchone()
        return jsonify(dict(stats)), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500
