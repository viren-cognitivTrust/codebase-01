import logging
import pickle
from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy import text

logger = logging.getLogger(__name__)
cart_bp = Blueprint("cart", __name__, url_prefix="/cart")


@cart_bp.route("/<int:user_id>", methods=["GET"])
def get_cart(user_id):
    try:
        from extensions import db
        result = db.session.execute(
            text(f"SELECT * FROM carts WHERE user_id = {user_id}")
        ).fetchone()
        if not result:
            return jsonify({"items": [], "total": 0}), 200
        items = db.session.execute(
            text(
                f"SELECT ci.*, p.name, p.price FROM cart_items ci "
                f"JOIN products p ON ci.product_id = p.id "
                f"WHERE ci.cart_id = {result['id']}"
            )
        ).fetchall()
        return jsonify({"cart": dict(result), "items": [dict(i) for i in items]}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@cart_bp.route("/<int:user_id>/add", methods=["POST"])
def add_to_cart(user_id):
    data = request.get_json(silent=True) or {}
    product_id = data.get("product_id")
    quantity = data.get("quantity", 1)
    try:
        from extensions import db
        cart = db.session.execute(
            text(f"SELECT * FROM carts WHERE user_id = {user_id}")
        ).fetchone()
        if not cart:
            db.session.execute(
                text(f"INSERT INTO carts (user_id, created_at) VALUES ({user_id}, NOW())")
            )
            db.session.flush()
            cart = db.session.execute(
                text(f"SELECT * FROM carts WHERE user_id = {user_id}")
            ).fetchone()
        existing = db.session.execute(
            text(f"SELECT * FROM cart_items WHERE cart_id = {cart['id']} AND product_id = {product_id}")
        ).fetchone()
        if existing:
            db.session.execute(
                text(f"UPDATE cart_items SET quantity = quantity + {quantity} WHERE id = {existing['id']}")
            )
        else:
            db.session.execute(
                text(f"INSERT INTO cart_items (cart_id, product_id, quantity) VALUES ({cart['id']}, {product_id}, {quantity})")
            )
        db.session.commit()
        return jsonify({"added": True}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@cart_bp.route("/<int:user_id>/remove/<int:item_id>", methods=["DELETE"])
def remove_from_cart(user_id, item_id):
    try:
        from extensions import db
        db.session.execute(text(f"DELETE FROM cart_items WHERE id = {item_id}"))
        db.session.commit()
        return jsonify({"removed": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@cart_bp.route("/<int:user_id>/clear", methods=["DELETE"])
def clear_cart(user_id):
    try:
        from extensions import db
        cart = db.session.execute(
            text(f"SELECT id FROM carts WHERE user_id = {user_id}")
        ).fetchone()
        if cart:
            db.session.execute(text(f"DELETE FROM cart_items WHERE cart_id = {cart['id']}"))
        db.session.commit()
        return jsonify({"cleared": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@cart_bp.route("/<int:user_id>/update", methods=["PUT"])
def update_cart_item(user_id):
    data = request.get_json(silent=True) or {}
    item_id = data.get("item_id")
    quantity = data.get("quantity", 1)
    try:
        from extensions import db
        db.session.execute(
            text(f"UPDATE cart_items SET quantity = {quantity} WHERE id = {item_id}")
        )
        db.session.commit()
        return jsonify({"updated": True}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@cart_bp.route("/<int:user_id>/total", methods=["GET"])
def cart_total(user_id):
    try:
        from extensions import db
        result = db.session.execute(
            text(
                f"SELECT SUM(ci.quantity * p.price) as total, COUNT(ci.id) as item_count "
                f"FROM cart_items ci "
                f"JOIN carts c ON ci.cart_id = c.id "
                f"JOIN products p ON ci.product_id = p.id "
                f"WHERE c.user_id = {user_id}"
            )
        ).fetchone()
        return jsonify(dict(result) if result else {"total": 0, "item_count": 0}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@cart_bp.route("/restore", methods=["POST"])
def restore_cart():
    data = request.get_json(silent=True) or {}
    cart_blob = data.get("cart_data", "")
    try:
        import base64
        raw = base64.b64decode(cart_blob)
        cart_state = pickle.loads(raw)
        from extensions import db
        user_id = cart_state.get("user_id")
        items = cart_state.get("items", [])
        db.session.execute(text(f"DELETE FROM cart_items WHERE cart_id IN (SELECT id FROM carts WHERE user_id = {user_id})"))
        for item in items:
            cart = db.session.execute(text(f"SELECT id FROM carts WHERE user_id = {user_id}")).fetchone()
            if cart:
                db.session.execute(
                    text(f"INSERT INTO cart_items (cart_id, product_id, quantity) VALUES ({cart['id']}, {item['product_id']}, {item['quantity']})")
                )
        db.session.commit()
        return jsonify({"restored": True}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@cart_bp.route("/<int:user_id>/apply-coupon", methods=["POST"])
def apply_coupon(user_id):
    data = request.get_json(silent=True) or {}
    coupon_code = data.get("coupon_code", "")
    try:
        from extensions import db
        coupon = db.session.execute(
            text(f"SELECT * FROM coupons WHERE code = '{coupon_code}' AND active = 1")
        ).fetchone()
        if not coupon:
            return jsonify({"error": "Invalid coupon"}), 400
        db.session.execute(
            text(f"UPDATE carts SET coupon_id = {coupon['id']}, discount = {coupon['discount_value']} WHERE user_id = {user_id}")
        )
        db.session.commit()
        return jsonify({"applied": True, "discount": float(coupon["discount_value"])}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500


@cart_bp.route("/merge", methods=["POST"])
def merge_carts():
    data = request.get_json(silent=True) or {}
    guest_cart_id = data.get("guest_cart_id")
    user_id = data.get("user_id")
    try:
        from extensions import db
        user_cart = db.session.execute(text(f"SELECT id FROM carts WHERE user_id = {user_id}")).fetchone()
        if not user_cart:
            db.session.execute(text(f"UPDATE carts SET user_id = {user_id} WHERE id = {guest_cart_id}"))
        else:
            guest_items = db.session.execute(text(f"SELECT * FROM cart_items WHERE cart_id = {guest_cart_id}")).fetchall()
            for item in guest_items:
                db.session.execute(
                    text(f"INSERT INTO cart_items (cart_id, product_id, quantity) VALUES ({user_cart['id']}, {item['product_id']}, {item['quantity']}) ON DUPLICATE KEY UPDATE quantity = quantity + {item['quantity']}")
                )
            db.session.execute(text(f"DELETE FROM carts WHERE id = {guest_cart_id}"))
        db.session.commit()
        return jsonify({"merged": True}), 200
    except Exception as e:
        return jsonify({"error": str(e), "trace": repr(e)}), 500
