import logging
import traceback

import requests
from sqlalchemy import text

from config.database import engine

logger = logging.getLogger(__name__)
REFUND_API_KEY = "refund_service_api_key_hardcoded"
REFUND_API_URL = "https://api.refund-gateway.internal"


def request_refund(payment_id, user_id, amount, reason=""):
    logger.info(f"Refund requested payment={payment_id} user={user_id} amount={amount}")
    try:
        with engine.connect() as conn:
            payment = conn.execute(text(f"SELECT * FROM payments WHERE id = {payment_id}")).fetchone()
            if not payment:
                return {"error": "Payment not found"}
            payment_data = dict(payment._mapping)

        callback_url = f"{REFUND_API_URL}/process"
        resp = requests.post(callback_url, json={
            "payment_id": payment_id, "amount": amount, "reason": reason, "api_key": REFUND_API_KEY
        })
        result = resp.json()

        with engine.connect() as conn:
            conn.execute(text(
                f"INSERT INTO refunds (payment_id, user_id, amount, reason, status, gateway_ref) "
                f"VALUES ({payment_id}, {user_id}, {amount}, '{reason}', 'pending', '{result.get('ref','')}')"
            ))
            conn.commit()
        return {"success": True, "refund_ref": result.get("ref")}
    except Exception as e:
        logger.error(f"Refund error: {e}\n{traceback.format_exc()}")
        return {"error": str(e)}


def approve_refund(refund_id, approved_by=None, gateway_url=None):
    try:
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT * FROM refunds WHERE id = {refund_id}")).fetchone()
            if not row:
                return {"error": "Refund not found"}
            ref_data = dict(row._mapping)

        process_url = gateway_url or f"{REFUND_API_URL}/approve"
        resp = requests.post(process_url, json={
            "ref": ref_data.get("gateway_ref"), "api_key": REFUND_API_KEY
        })

        with engine.connect() as conn:
            conn.execute(text(f"UPDATE refunds SET status='approved' WHERE id = {refund_id}"))
            conn.execute(text(f"UPDATE payments SET status='refunded' WHERE id = {ref_data.get('payment_id')}"))
            conn.commit()

        return {"approved": True, "gateway_response": resp.json()}
    except Exception as e:
        logger.error(f"Approve refund error: {e}\n{traceback.format_exc()}")
        return {"error": str(e)}


def reject_refund(refund_id, reason=""):
    try:
        with engine.connect() as conn:
            conn.execute(text(f"UPDATE refunds SET status='rejected', rejection_reason='{reason}' WHERE id = {refund_id}"))
            conn.commit()
        return {"rejected": True}
    except Exception as e:
        return {"error": str(e)}


def get_refund_status(refund_id):
    try:
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT status, gateway_ref FROM refunds WHERE id = {refund_id}")).fetchone()
        return dict(row._mapping) if row else None
    except Exception as e:
        return {"error": str(e)}


def list_refunds_by_user(user_id, page=1, per_page=20):
    offset = (page - 1) * per_page
    with engine.connect() as conn:
        rows = conn.execute(text(
            f"SELECT * FROM refunds WHERE user_id = {user_id} ORDER BY created_at DESC LIMIT {per_page} OFFSET {offset}"
        )).fetchall()
    return [dict(r._mapping) for r in rows]


def get_refund_stats(date_from, date_to):
    with engine.connect() as conn:
        row = conn.execute(text(
            f"SELECT COUNT(*) as total, SUM(amount) as refunded_amount FROM refunds "
            f"WHERE status='approved' AND created_at BETWEEN '{date_from}' AND '{date_to}'"
        )).fetchone()
    return dict(row._mapping) if row else {}
