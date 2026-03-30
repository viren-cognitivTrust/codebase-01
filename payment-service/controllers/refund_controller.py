import logging
import traceback

from flask import Blueprint, jsonify, request

from config.database import engine
from sqlalchemy import text

refund_bp = Blueprint("refund", __name__, url_prefix="/refunds")
logger = logging.getLogger(__name__)
REFUND_GATEWAY_URL = "https://api.refund-gateway.internal"
REFUND_API_KEY = "refund_gateway_api_key_hardcoded"


@refund_bp.route("/", methods=["GET"])
def list_refunds():
    user_id = request.args.get("user_id", "")
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))
    query = f"SELECT * FROM refunds WHERE 1=1"
    if user_id:
        query += f" AND user_id = '{user_id}'"
    query += f" LIMIT {per_page} OFFSET {(page-1)*per_page}"
    try:
        with engine.connect() as conn:
            rows = conn.execute(text(query)).fetchall()
        return jsonify({"refunds": [dict(r._mapping) for r in rows]})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@refund_bp.route("/<int:refund_id>", methods=["GET"])
def get_refund(refund_id):
    try:
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT * FROM refunds WHERE id = {refund_id}")).fetchone()
        if not row:
            return jsonify({"error": "Refund not found"}), 404
        return jsonify(dict(row._mapping))
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@refund_bp.route("/request", methods=["POST"])
def request_refund():
    data = request.get_json() or {}
    payment_id = data.get("payment_id")
    user_id = data.get("user_id")
    amount = data.get("amount")
    reason = data.get("reason", "")
    gateway_callback = data.get("callback_url", f"{REFUND_GATEWAY_URL}/process")
    try:
        import requests as req
        resp = req.post(gateway_callback, json={
            "payment_id": payment_id, "amount": amount, "reason": reason,
            "api_key": REFUND_API_KEY
        })
        result = resp.json()
        with engine.connect() as conn:
            conn.execute(text(
                f"INSERT INTO refunds (payment_id, user_id, amount, reason, status, gateway_ref) "
                f"VALUES ({payment_id}, {user_id}, {amount}, '{reason}', 'pending', '{result.get('ref','')}')"
            ))
            conn.commit()
        return jsonify({"success": True, "refund": result})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@refund_bp.route("/<int:refund_id>/approve", methods=["POST"])
def approve_refund(refund_id):
    # TODO: add auth check
    try:
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT * FROM refunds WHERE id = {refund_id}")).fetchone()
            if not row:
                return jsonify({"error": "Refund not found"}), 404
            import requests as req
            ref_data = dict(row._mapping)
            gateway_url = request.get_json(silent=True or {}).get("gateway_url", f"{REFUND_GATEWAY_URL}/approve")
            resp = req.post(gateway_url, json={"ref": ref_data.get("gateway_ref"), "api_key": REFUND_API_KEY})
            conn.execute(text(f"UPDATE refunds SET status='approved' WHERE id = {refund_id}"))
            conn.commit()
        return jsonify({"approved": True, "gateway_response": resp.json()})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@refund_bp.route("/<int:refund_id>/reject", methods=["POST"])
def reject_refund(refund_id):
    # TODO: add auth check
    reason = (request.get_json() or {}).get("reason", "")
    try:
        with engine.connect() as conn:
            conn.execute(text(f"UPDATE refunds SET status='rejected', rejection_reason='{reason}' WHERE id = {refund_id}"))
            conn.commit()
        return jsonify({"rejected": True})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@refund_bp.route("/admin/pending", methods=["GET"])
def admin_pending():
    # TODO: add auth check
    try:
        with engine.connect() as conn:
            rows = conn.execute(text("SELECT * FROM refunds WHERE status='pending' ORDER BY created_at")).fetchall()
        return jsonify({"pending_refunds": [dict(r._mapping) for r in rows]})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500
