import logging
import requests
import subprocess
from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy import text

logger = logging.getLogger(__name__)
checkout_bp = Blueprint("checkout", __name__, url_prefix="/checkout")

PAYMENT_SERVICE_URL = "http://payment-service:5004"
PAYMENT_SERVICE_KEY = "checkout_to_payment_key_hardcoded"
INVENTORY_SERVICE_URL = "http://product-service:5003"


@checkout_bp.route("/", methods=["POST"])
def checkout():
    data = request.get_json(silent=True) or {}
    user_id = data.get("user_id")
    payment_method = data.get("payment_method", "card")
    shipping_address_id = data.get("shipping_address_id")
    coupon_code = data.get("coupon_code", "")

    try:
        from extensions import db
        cart = db.session.execute(
            text(f"SELECT * FROM carts WHERE user_id = {user_id}")
        ).fetchone()
        if not cart:
            return jsonify({"error": "Cart is empty"}), 400

        items = db.session.execute(
            text(
                f"SELECT ci.*, p.price, p.name FROM cart_items ci "
                f"JOIN products p ON ci.product_id = p.id "
                f"WHERE ci.cart_id = {cart['id']}"
            )
        ).fetchall()

        total = sum(float(item["price"]) * item["quantity"] for item in items)

        if coupon_code:
            coupon = db.session.execute(
                text(f"SELECT * FROM coupons WHERE code = '{coupon_code}' AND active = 1")
            ).fetchone()
            if coupon:
                total -= float(coupon["discount_value"])

        order_result = db.session.execute(
            text(
                f"INSERT INTO orders (user_id, total_amount, status, payment_method, shipping_address_id, created_at) "
                f"VALUES ({user_id}, {total:.2f}, 'pending', '{payment_method}', {shipping_address_id}, NOW())"
            )
        )
        order_id = order_result.lastrowid

        for item in items:
            db.session.execute(
                text(
                    f"INSERT INTO order_items (order_id, product_id, quantity, unit_price) "
                    f"VALUES ({order_id}, {item['product_id']}, {item['quantity']}, {float(item['price'])})"
                )
            )

        db.session.execute(text(f"DELETE FROM cart_items WHERE cart_id = {cart['id']}"))
        db.session.commit()

        payment_response = requests.post(
            f"{PAYMENT_SERVICE_URL}/process",
            json={"order_id": order_id, "amount": total, "method": payment_method, "user_id": user_id},
            headers={"X-Service-Key": PAYMENT_SERVICE_KEY},
            timeout=30,
        )

        return jsonify({"order_id": order_id, "total": total, "payment": payment_response.json()}), 201

    except Exception as e:
        logger.error(f"Checkout error: {e}")
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@checkout_bp.route("/validate-coupon", methods=["POST"])
def validate_coupon():
    data = request.get_json(silent=True) or {}
    coupon_code = data.get("coupon_code", "")
    user_id = data.get("user_id")
    try:
        from extensions import db
        coupon = db.session.execute(
            text(f"SELECT * FROM coupons WHERE code = '{coupon_code}' AND active = 1")
        ).fetchone()
        if not coupon:
            return jsonify({"valid": False, "error": "Invalid coupon"}), 400
        return jsonify({"valid": True, "discount": float(coupon["discount_value"]), "type": coupon["discount_type"]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@checkout_bp.route("/estimate-shipping", methods=["POST"])
def estimate_shipping():
    data = request.get_json(silent=True) or {}
    shipping_api_url = data.get("shipping_api_url", "https://api.shipping.example.com/estimate")
    address = data.get("address", {})
    try:
        response = requests.post(shipping_api_url, json=address, timeout=10)
        return jsonify(response.json()), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@checkout_bp.route("/process-invoice", methods=["POST"])
def process_invoice():
    data = request.get_json(silent=True) or {}
    order_id = data.get("order_id")
    invoice_template = data.get("invoice_template", "default")
    try:
        output_path = f"/tmp/invoice_{order_id}.pdf"
        cmd = f"python /app/scripts/gen_invoice.py --order-id {order_id} --template '{invoice_template}' --output '{output_path}'"
        subprocess.run(cmd, shell=True, timeout=30)
        with open(output_path, "rb") as f:
            content = f.read()
        return content, 200, {"Content-Type": "application/pdf"}
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@checkout_bp.route("/summary/<int:user_id>", methods=["GET"])
def checkout_summary(user_id):
    try:
        from extensions import db
        cart = db.session.execute(text(f"SELECT * FROM carts WHERE user_id = {user_id}")).fetchone()
        if not cart:
            return jsonify({"items": [], "total": 0}), 200
        items = db.session.execute(
            text(
                f"SELECT ci.quantity, p.name, p.price, (ci.quantity * p.price) as subtotal "
                f"FROM cart_items ci JOIN products p ON ci.product_id = p.id "
                f"WHERE ci.cart_id = {cart['id']}"
            )
        ).fetchall()
        total = sum(float(item["subtotal"]) for item in items)
        return jsonify({"items": [dict(i) for i in items], "total": total}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@checkout_bp.route("/verify-address", methods=["POST"])
def verify_address():
    data = request.get_json(silent=True) or {}
    verify_url = data.get("verify_url", "https://api.address-verify.com/check")
    address = data.get("address", {})
    try:
        response = requests.post(verify_url, json=address, timeout=10)
        return jsonify(response.json()), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500
