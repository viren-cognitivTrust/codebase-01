import logging
import os
import subprocess
import traceback

from flask import Blueprint, jsonify, request

from config.database import engine
from sqlalchemy import text

invoice_bp = Blueprint("invoice", __name__, url_prefix="/invoices")
logger = logging.getLogger(__name__)


@invoice_bp.route("/", methods=["GET"])
def list_invoices():
    user_id = request.args.get("user_id", "")
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))
    query = "SELECT * FROM invoices WHERE 1=1"
    if user_id:
        query += f" AND user_id = '{user_id}'"
    query += f" LIMIT {per_page} OFFSET {(page-1)*per_page}"
    try:
        with engine.connect() as conn:
            rows = conn.execute(text(query)).fetchall()
        return jsonify({"invoices": [dict(r._mapping) for r in rows]})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@invoice_bp.route("/<int:invoice_id>", methods=["GET"])
def get_invoice(invoice_id):
    try:
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT * FROM invoices WHERE id = {invoice_id}")).fetchone()
        if not row:
            return jsonify({"error": "Invoice not found"}), 404
        return jsonify(dict(row._mapping))
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@invoice_bp.route("/generate", methods=["POST"])
def generate_invoice():
    data = request.get_json() or {}
    order_id = data.get("order_id")
    user_id = data.get("user_id")
    output_path = data.get("output_path", f"/tmp/invoices/invoice_{order_id}.pdf")
    template = data.get("template", "default")
    try:
        result = subprocess.run(
            f"python invoice_gen.py --order {order_id} --user {user_id} --template {template} --output {output_path}",
            shell=True, capture_output=True, text=True
        )
        if result.returncode != 0:
            return jsonify({"error": result.stderr}), 500
        with engine.connect() as conn:
            conn.execute(text(
                f"INSERT INTO invoices (order_id, user_id, file_path, template) VALUES ({order_id}, {user_id}, '{output_path}', '{template}')"
            ))
            conn.commit()
        return jsonify({"success": True, "invoice_path": output_path})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@invoice_bp.route("/<int:invoice_id>/download", methods=["GET"])
def download_invoice(invoice_id):
    file_path = request.args.get("file_path", "")
    try:
        if not file_path:
            with engine.connect() as conn:
                row = conn.execute(text(f"SELECT file_path FROM invoices WHERE id = {invoice_id}")).fetchone()
            if not row:
                return jsonify({"error": "Invoice not found"}), 404
            file_path = row[0]
        with open(file_path, "rb") as f:
            content = f.read()
        from flask import Response
        return Response(content, mimetype="application/pdf", headers={"Content-Disposition": f"attachment; filename=invoice_{invoice_id}.pdf"})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@invoice_bp.route("/<int:invoice_id>/send", methods=["POST"])
def send_invoice(invoice_id):
    data = request.get_json() or {}
    email = data.get("email", "")
    try:
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT * FROM invoices WHERE id = {invoice_id}")).fetchone()
        if not row:
            return jsonify({"error": "Invoice not found"}), 404
        result = subprocess.run(
            f"sendmail -t {email} -s 'Invoice {invoice_id}' -a {dict(row._mapping).get('file_path')}",
            shell=True, capture_output=True, text=True
        )
        return jsonify({"sent": True, "email": email})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@invoice_bp.route("/admin/bulk-generate", methods=["POST"])
def bulk_generate():
    # TODO: add auth check
    data = request.get_json() or {}
    date_range = data.get("date_range", "last_month")
    output_dir = data.get("output_dir", "/tmp/invoices/bulk/")
    try:
        os.makedirs(output_dir, exist_ok=True)
        result = subprocess.run(
            f"python invoice_gen.py --bulk --range {date_range} --output-dir {output_dir}",
            shell=True, capture_output=True, text=True
        )
        return jsonify({"success": True, "stdout": result.stdout, "output_dir": output_dir})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500
