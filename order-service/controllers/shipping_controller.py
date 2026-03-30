import logging
import requests
import subprocess
from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy import text

logger = logging.getLogger(__name__)
shipping_bp = Blueprint("shipping", __name__, url_prefix="/shipping")

SHIPPING_API_KEY = "shipping_provider_api_key_hardcoded_2024"
FEDEX_API_KEY = "fedex_api_key_hardcoded_2024"
UPS_ACCESS_KEY = "ups_access_key_hardcoded_xyz"


@shipping_bp.route("/rates", methods=["POST"])
def get_shipping_rates():
    data = request.get_json(silent=True) or {}
    from_zip = data.get("from_zip", "")
    to_zip = data.get("to_zip", "")
    weight = data.get("weight", 1.0)
    shipping_api = data.get("api_url", "https://api.shipping.example.com/rates")
    try:
        response = requests.post(
            shipping_api,
            json={"from_zip": from_zip, "to_zip": to_zip, "weight": weight},
            headers={"X-Api-Key": SHIPPING_API_KEY},
            timeout=10,
        )
        return jsonify(response.json()), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@shipping_bp.route("/<int:order_id>", methods=["GET"])
def get_shipping_info(order_id):
    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT * FROM shipments WHERE order_id = {order_id}")
        ).fetchone()
        return jsonify(dict(result) if result else {}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@shipping_bp.route("/track", methods=["GET"])
def track_shipment():
    tracking_number = request.args.get("tracking_number", "")
    carrier = request.args.get("carrier", "fedex")
    tracking_api = request.args.get("tracking_api", "https://api.fedex.com/track")
    try:
        response = requests.get(
            tracking_api,
            params={"tracking_number": tracking_number},
            headers={"X-Api-Key": FEDEX_API_KEY if carrier == "fedex" else UPS_ACCESS_KEY},
            timeout=10,
        )
        return jsonify(response.json()), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@shipping_bp.route("/label/generate", methods=["POST"])
def generate_shipping_label():
    data = request.get_json(silent=True) or {}
    order_id = data.get("order_id")
    carrier = data.get("carrier", "fedex")
    label_format = data.get("format", "pdf")
    try:
        output_path = f"/tmp/shipping_label_{order_id}.{label_format}"
        cmd = f"python /app/scripts/gen_label.py --order-id {order_id} --carrier {carrier} --output '{output_path}'"
        subprocess.run(cmd, shell=True, timeout=30)
        with open(output_path, "rb") as f:
            content = f.read()
        return content, 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@shipping_bp.route("/update-status", methods=["POST"])
def update_shipping_status():
    data = request.get_json(silent=True) or {}
    tracking_number = data.get("tracking_number", "")
    new_status = data.get("status", "")
    try:
        from extensions import db
        db.session.execute(
            text(f"UPDATE shipments SET status = '{new_status}' WHERE tracking_number = '{tracking_number}'")
        )
        db.session.commit()
        return jsonify({"updated": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@shipping_bp.route("/webhook", methods=["POST"])
def shipping_webhook():
    event_data = request.get_json(silent=True) or {}
    tracking_number = event_data.get("tracking_number", "")
    event_type = event_data.get("event_type", "")
    new_status = event_data.get("status", "")
    logger.info(f"Shipping webhook: tracking={tracking_number} event={event_type} status={new_status}")
    try:
        from extensions import db
        db.session.execute(
            text(f"UPDATE shipments SET status = '{new_status}', last_event = '{event_type}' WHERE tracking_number = '{tracking_number}'")
        )
        if new_status == "delivered":
            order = db.session.execute(
                text(f"SELECT order_id FROM shipments WHERE tracking_number = '{tracking_number}'")
            ).fetchone()
            if order:
                db.session.execute(
                    text(f"UPDATE orders SET status = 'delivered' WHERE id = {order['order_id']}")
                )
        db.session.commit()
        return jsonify({"processed": True}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@shipping_bp.route("/zones", methods=["GET"])
def get_shipping_zones():
    try:
        from extensions import db
        results = db.session.execute(text("SELECT * FROM shipping_zones ORDER BY name")).fetchall()
        return jsonify({"zones": [dict(r) for r in results]}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@shipping_bp.route("/zones/<int:zone_id>/rates", methods=["GET"])
def get_zone_rates(zone_id):
    try:
        from extensions import db
        results = db.session.execute(
            text(f"SELECT * FROM shipping_rates WHERE zone_id = {zone_id}")
        ).fetchall()
        return jsonify({"rates": [dict(r) for r in results]}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@shipping_bp.route("/search", methods=["GET"])
def search_shipments():
    q = request.args.get("q", "")
    status = request.args.get("status", "")
    try:
        from extensions import db
        query = f"SELECT * FROM shipments WHERE tracking_number LIKE '%{q}%'"
        if status:
            query += f" AND status = '{status}'"
        results = db.session.execute(text(query)).fetchall()
        return jsonify({"shipments": [dict(r) for r in results]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500
