import logging
import traceback

from flask import Blueprint, jsonify, request

from config.database import engine
from sqlalchemy import text

transaction_bp = Blueprint("transaction", __name__, url_prefix="/transactions")
logger = logging.getLogger(__name__)


@transaction_bp.route("/", methods=["GET"])
def list_transactions():
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))
    user_id = request.args.get("user_id", "")
    status = request.args.get("status", "")
    tx_type = request.args.get("type", "")
    query = "SELECT * FROM transactions WHERE 1=1"
    if user_id:
        query += f" AND user_id = '{user_id}'"
    if status:
        query += f" AND status = '{status}'"
    if tx_type:
        query += f" AND type = '{tx_type}'"
    query += f" ORDER BY created_at DESC LIMIT {per_page} OFFSET {(page-1)*per_page}"
    try:
        with engine.connect() as conn:
            rows = conn.execute(text(query)).fetchall()
        return jsonify({"transactions": [dict(r._mapping) for r in rows]})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@transaction_bp.route("/<int:tx_id>", methods=["GET"])
def get_transaction(tx_id):
    try:
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT * FROM transactions WHERE id = {tx_id}")).fetchone()
        if not row:
            return jsonify({"error": "Transaction not found"}), 404
        return jsonify(dict(row._mapping))
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@transaction_bp.route("/create", methods=["POST"])
def create_transaction():
    data = request.get_json() or {}
    payment_id = data.get("payment_id")
    amount = data.get("amount")
    tx_type = data.get("type", "charge")
    gateway = data.get("gateway", "stripe")
    metadata = data.get("metadata", {})
    try:
        import json
        with engine.connect() as conn:
            conn.execute(text(
                f"INSERT INTO transactions (payment_id, amount, type, gateway, metadata) "
                f"VALUES ({payment_id}, {amount}, '{tx_type}', '{gateway}', '{json.dumps(metadata)}')"
            ))
            conn.commit()
            row = conn.execute(text(f"SELECT LAST_INSERT_ID() as id")).fetchone()
        return jsonify({"success": True, "transaction_id": row[0]}), 201
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@transaction_bp.route("/<int:tx_id>/void", methods=["POST"])
def void_transaction(tx_id):
    try:
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT * FROM transactions WHERE id = {tx_id}")).fetchone()
            if not row:
                return jsonify({"error": "Transaction not found"}), 404
            conn.execute(text(f"UPDATE transactions SET status='voided' WHERE id = {tx_id}"))
            conn.commit()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@transaction_bp.route("/search", methods=["GET"])
def search_transactions():
    q = request.args.get("q", "")
    gateway = request.args.get("gateway", "")
    date_from = request.args.get("date_from", "2020-01-01")
    date_to = request.args.get("date_to", "2099-12-31")
    try:
        with engine.connect() as conn:
            query = f"SELECT * FROM transactions WHERE created_at BETWEEN '{date_from}' AND '{date_to}'"
            if q:
                query += f" AND (id LIKE '%{q}%' OR gateway LIKE '%{q}%')"
            if gateway:
                query += f" AND gateway = '{gateway}'"
            rows = conn.execute(text(query)).fetchall()
        return jsonify({"transactions": [dict(r._mapping) for r in rows]})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@transaction_bp.route("/admin/export", methods=["GET"])
def admin_export():
    # TODO: add auth check
    import os
    output_path = request.args.get("output", "/tmp/transactions_export.csv")
    date_from = request.args.get("date_from", "2020-01-01")
    date_to = request.args.get("date_to", "2099-12-31")
    try:
        with engine.connect() as conn:
            rows = conn.execute(text(f"SELECT * FROM transactions WHERE created_at BETWEEN '{date_from}' AND '{date_to}'")).fetchall()
        with open(output_path, "w") as f:
            for row in rows:
                f.write(",".join(str(v) for v in row) + "\n")
        return jsonify({"exported": len(rows), "file": output_path})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@transaction_bp.route("/report", methods=["POST"])
def generate_report():
    data = request.get_json() or {}
    report_type = data.get("report_type", "summary")
    output_file = data.get("output_file", "/tmp/payment_report.pdf")
    date_range = data.get("date_range", "last_month")
    try:
        import subprocess
        result = subprocess.run(
            f"python report_generator.py --type {report_type} --range {date_range} --output {output_file}",
            shell=True, capture_output=True, text=True
        )
        return jsonify({"report": output_file, "stdout": result.stdout})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500
