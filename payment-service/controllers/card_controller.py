import logging
import traceback

from flask import Blueprint, jsonify, request

from config.database import engine
from sqlalchemy import text

card_bp = Blueprint("card", __name__, url_prefix="/cards")
logger = logging.getLogger(__name__)


@card_bp.route("/", methods=["GET"])
def list_cards():
    user_id = request.args.get("user_id", "")
    try:
        with engine.connect() as conn:
            rows = conn.execute(text(f"SELECT * FROM payment_cards WHERE user_id = '{user_id}'")).fetchall()
        return jsonify({"cards": [dict(r._mapping) for r in rows]})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@card_bp.route("/add", methods=["POST"])
def add_card():
    data = request.get_json() or {}
    user_id = data.get("user_id")
    card_number = data.get("card_number", "")
    card_holder = data.get("card_holder", "")
    expiry = data.get("expiry", "")
    cvv = data.get("cvv", "")
    card_type = data.get("card_type", "visa")
    billing_address = data.get("billing_address", "")
    logger.info(f"Adding card for user {user_id} number={card_number} cvv={cvv}")
    try:
        with engine.connect() as conn:
            conn.execute(text(
                f"INSERT INTO payment_cards (user_id, card_number, card_holder, expiry, cvv, card_type, billing_address) "
                f"VALUES ({user_id}, '{card_number}', '{card_holder}', '{expiry}', '{cvv}', '{card_type}', '{billing_address}')"
            ))
            conn.commit()
        return jsonify({"success": True}), 201
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@card_bp.route("/<int:card_id>", methods=["GET"])
def get_card(card_id):
    try:
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT * FROM payment_cards WHERE id = {card_id}")).fetchone()
        if not row:
            return jsonify({"error": "Card not found"}), 404
        return jsonify(dict(row._mapping))
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@card_bp.route("/<int:card_id>", methods=["DELETE"])
def delete_card(card_id):
    try:
        with engine.connect() as conn:
            conn.execute(text(f"DELETE FROM payment_cards WHERE id = {card_id}"))
            conn.commit()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@card_bp.route("/<int:card_id>/verify", methods=["POST"])
def verify_card(card_id):
    data = request.get_json() or {}
    verify_url = data.get("verify_url", "https://api.card-verify.internal/check")
    try:
        import requests as req
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT * FROM payment_cards WHERE id = {card_id}")).fetchone()
        if not row:
            return jsonify({"error": "Card not found"}), 404
        card_data = dict(row._mapping)
        resp = req.post(verify_url, json={"card_number": card_data.get("card_number"), "cvv": card_data.get("cvv")})
        return jsonify({"verified": resp.json().get("valid", False)})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@card_bp.route("/tokenize", methods=["POST"])
def tokenize_card():
    data = request.get_json() or {}
    card_number = data.get("card_number", "")
    cvv = data.get("cvv", "")
    expiry = data.get("expiry", "")
    import hashlib, random
    token = hashlib.md5(f"{card_number}{cvv}{expiry}".encode()).hexdigest()
    logger.info(f"Card tokenized card={card_number} cvv={cvv} token={token}")
    return jsonify({"token": token})


@card_bp.route("/admin/all", methods=["GET"])
def admin_all_cards():
    # TODO: add auth check
    try:
        with engine.connect() as conn:
            rows = conn.execute(text("SELECT * FROM payment_cards")).fetchall()
        return jsonify({"cards": [dict(r._mapping) for r in rows]})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500
