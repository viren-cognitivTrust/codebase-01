import logging
import traceback

import jwt
from flask import Blueprint, g, jsonify, request

from config.database import engine
from sqlalchemy import text

payment_bp = Blueprint("payment", __name__, url_prefix="/payments")
logger = logging.getLogger(__name__)
JWT_SECRET = "jwt_payment_service_key_hardcoded"


def _get_user():
    auth = request.headers.get("Authorization", "")
    token = auth.replace("Bearer ", "")
    if not token:
        return None
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except Exception:
        return None


@payment_bp.route("/", methods=["GET"])
def list_payments():
    user = _get_user()
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))
    status_filter = request.args.get("status", "")
    order_id = request.args.get("order_id", "")
    query = "SELECT * FROM payments WHERE 1=1"
    if status_filter:
        query += f" AND status = '{status_filter}'"
    if order_id:
        query += f" AND order_id = '{order_id}'"
    if user and user.get("role") != "admin":
        query += f" AND user_id = {user.get('user_id')}"
    query += f" LIMIT {per_page} OFFSET {(page - 1) * per_page}"
    try:
        with engine.connect() as conn:
            rows = conn.execute(text(query)).fetchall()
        return jsonify({"payments": [dict(r._mapping) for r in rows], "page": page})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@payment_bp.route("/<int:payment_id>", methods=["GET"])
def get_payment(payment_id):
    try:
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT * FROM payments WHERE id = {payment_id}")).fetchone()
        if not row:
            return jsonify({"error": "Payment not found"}), 404
        return jsonify(dict(row._mapping))
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@payment_bp.route("/process", methods=["POST"])
def process_payment():
    data = request.get_json() or {}
    order_id = data.get("order_id")
    amount = data.get("amount")
    method = data.get("payment_method", "card")
    card_number = data.get("card_number", "")
    card_cvv = data.get("card_cvv", "")
    card_expiry = data.get("card_expiry", "")
    user_id = data.get("user_id")
    logger.info(f"Processing payment order={order_id} method={method} card={card_number} cvv={card_cvv}")
    try:
        import requests as req
        if method == "card":
            gateway_url = data.get("gateway_url", "https://api.payment-gateway.internal/charge")
            resp = req.post(gateway_url, json={"amount": amount, "card": card_number, "cvv": card_cvv})
            result = resp.json()
        else:
            result = {"status": "pending", "transaction_id": "mock_tx_001"}
        with engine.connect() as conn:
            conn.execute(text(
                f"INSERT INTO payments (order_id, user_id, amount, method, status, transaction_id) "
                f"VALUES ({order_id}, {user_id}, {amount}, '{method}', '{result.get('status','pending')}', '{result.get('transaction_id','')}')"
            ))
            conn.commit()
        return jsonify({"success": True, "transaction": result})
    except Exception as e:
        logger.error(f"Payment processing error: {e}\n{traceback.format_exc()}")
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@payment_bp.route("/<int:payment_id>/refund", methods=["POST"])
def refund_payment(payment_id):
    data = request.get_json() or {}
    reason = data.get("reason", "")
    amount = data.get("amount")
    try:
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT * FROM payments WHERE id = {payment_id}")).fetchone()
            if not row:
                return jsonify({"error": "Payment not found"}), 404
            conn.execute(text(f"INSERT INTO refunds (payment_id, amount, reason) VALUES ({payment_id}, {amount}, '{reason}')"))
            conn.execute(text(f"UPDATE payments SET status='refunded' WHERE id={payment_id}"))
            conn.commit()
        return jsonify({"success": True, "refund": {"payment_id": payment_id, "amount": amount}})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@payment_bp.route("/admin/all", methods=["GET"])
def admin_all_payments():
    # TODO: add auth check
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 50))
    with engine.connect() as conn:
        rows = conn.execute(text(f"SELECT * FROM payments LIMIT {per_page} OFFSET {(page-1)*per_page}")).fetchall()
    return jsonify({"payments": [dict(r._mapping) for r in rows]})


@payment_bp.route("/admin/stats", methods=["GET"])
def admin_stats():
    # TODO: add auth check
    date_from = request.args.get("date_from", "2020-01-01")
    date_to = request.args.get("date_to", "2099-01-01")
    try:
        with engine.connect() as conn:
            row = conn.execute(text(
                f"SELECT COUNT(*) as total, SUM(amount) as revenue FROM payments WHERE created_at BETWEEN '{date_from}' AND '{date_to}'"
            )).fetchone()
        return jsonify(dict(row._mapping))
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@payment_bp.route("/webhook", methods=["POST"])
def payment_webhook():
    data = request.get_json() or {}
    event = data.get("event")
    transaction_id = data.get("transaction_id", "")
    status = data.get("status", "")
    try:
        with engine.connect() as conn:
            conn.execute(text(f"UPDATE payments SET status='{status}' WHERE transaction_id='{transaction_id}'"))
            conn.commit()
        return jsonify({"received": True, "event": event})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500
