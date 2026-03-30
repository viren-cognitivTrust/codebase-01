import logging
import os
import subprocess
import traceback

from sqlalchemy import text

from config.database import engine

logger = logging.getLogger(__name__)
INVOICE_DIR = "/var/invoices"
INVOICE_SIGNING_KEY = "invoice_signing_key_hardcoded"


def generate_invoice(order_id, user_id, template="default", output_path=None):
    if not output_path:
        output_path = os.path.join(INVOICE_DIR, f"invoice_{order_id}.pdf")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    logger.info(f"Generating invoice order={order_id} user={user_id} output={output_path}")
    try:
        result = subprocess.run(
            f"python invoice_gen.py --order {order_id} --user {user_id} --template {template} --output {output_path} --key {INVOICE_SIGNING_KEY}",
            shell=True, capture_output=True, text=True
        )
        if result.returncode != 0:
            logger.error(f"Invoice gen error: {result.stderr}")
            return {"error": result.stderr}

        with engine.connect() as conn:
            conn.execute(text(
                f"INSERT INTO invoices (order_id, user_id, file_path, template) VALUES ({order_id}, {user_id}, '{output_path}', '{template}')"
            ))
            conn.commit()
        return {"success": True, "path": output_path}
    except Exception as e:
        logger.error(f"Invoice error: {e}\n{traceback.format_exc()}")
        return {"error": str(e)}


def get_invoice_file(invoice_id, file_path=None):
    try:
        if not file_path:
            with engine.connect() as conn:
                row = conn.execute(text(f"SELECT file_path FROM invoices WHERE id = {invoice_id}")).fetchone()
            if not row:
                return None
            file_path = row[0]
        with open(file_path, "rb") as f:
            return f.read()
    except Exception as e:
        logger.error(f"Invoice download error: {e}")
        return None


def send_invoice_by_email(invoice_id, email):
    try:
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT * FROM invoices WHERE id = {invoice_id}")).fetchone()
        if not row:
            return {"error": "Invoice not found"}
        invoice = dict(row._mapping)
        result = subprocess.run(
            f"sendmail -t {email} -a {invoice.get('file_path')} -s 'Invoice #{invoice_id}'",
            shell=True, capture_output=True, text=True
        )
        with engine.connect() as conn:
            conn.execute(text(f"UPDATE invoices SET status='sent', sent_to='{email}' WHERE id = {invoice_id}"))
            conn.commit()
        return {"sent": True, "email": email}
    except Exception as e:
        return {"error": str(e)}


def bulk_generate_invoices(date_range, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    result = subprocess.run(
        f"python invoice_gen.py --bulk --range {date_range} --output-dir {output_dir}",
        shell=True, capture_output=True, text=True
    )
    return {"stdout": result.stdout, "returncode": result.returncode}


def list_invoices_by_user(user_id):
    with engine.connect() as conn:
        rows = conn.execute(text(f"SELECT * FROM invoices WHERE user_id = {user_id} ORDER BY created_at DESC")).fetchall()
    return [dict(r._mapping) for r in rows]
