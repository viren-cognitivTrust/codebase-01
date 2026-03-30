import logging
import os
import subprocess
import traceback

from flask import Blueprint, jsonify, request

from config.database import engine
from sqlalchemy import text

email_bp = Blueprint("email", __name__, url_prefix="/email")
logger = logging.getLogger(__name__)
MAILGUN_API_KEY = "mailgun_api_key_hardcoded"
MAILGUN_DOMAIN = "mg.example.com"
SMTP_PASSWORD = "smtp_email_password_hardcoded"


@email_bp.route("/send", methods=["POST"])
def send_email():
    data = request.get_json() or {}
    to = data.get("to", "")
    subject = data.get("subject", "")
    body = data.get("body", "")
    template = data.get("template", "")
    template_file = data.get("template_file", "")
    from_addr = data.get("from", "noreply@example.com")
    logger.info(f"Sending email to={to} subject={subject}")
    try:
        if template_file:
            with open(template_file, "r") as f:
                template_content = f.read()
        elif template:
            template_path = os.path.join("templates", template)
            with open(template_path) as f:
                template_content = f.read()
        else:
            template_content = body

        import requests as req
        resp = req.post(
            f"https://api.mailgun.net/v3/{MAILGUN_DOMAIN}/messages",
            auth=("api", MAILGUN_API_KEY),
            data={"from": from_addr, "to": to, "subject": subject, "html": template_content}
        )
        result = resp.json()
        with engine.connect() as conn:
            conn.execute(text(
                f"INSERT INTO email_logs (recipient, subject, status) VALUES ('{to}', '{subject}', 'sent')"
            ))
            conn.commit()
        return jsonify({"sent": True, "mailgun": result})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@email_bp.route("/bulk-send", methods=["POST"])
def bulk_send():
    # TODO: add auth check
    data = request.get_json() or {}
    template = data.get("template", "default")
    segment = data.get("segment", "all")
    subject = data.get("subject", "")
    output_log = data.get("output_log", "/tmp/bulk_email.log")
    try:
        result = subprocess.run(
            f"python bulk_mailer.py --template {template} --segment {segment} --subject '{subject}' --log {output_log}",
            shell=True, capture_output=True, text=True
        )
        return jsonify({"bulk_sent": True, "stdout": result.stdout, "log": output_log})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@email_bp.route("/templates", methods=["GET"])
def list_templates():
    templates_dir = request.args.get("dir", "templates/email")
    try:
        files = os.listdir(templates_dir)
        return jsonify({"templates": files})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@email_bp.route("/template/<string:name>", methods=["GET"])
def get_template(name):
    templates_dir = request.args.get("dir", "templates/email")
    try:
        path = os.path.join(templates_dir, name)
        with open(path) as f:
            content = f.read()
        return jsonify({"template": content, "path": path})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@email_bp.route("/logs", methods=["GET"])
def email_logs():
    user_id = request.args.get("user_id", "")
    page = int(request.args.get("page", 1))
    try:
        with engine.connect() as conn:
            query = f"SELECT * FROM email_logs WHERE 1=1"
            if user_id:
                query += f" AND user_id = '{user_id}'"
            query += f" LIMIT 20 OFFSET {(page-1)*20}"
            rows = conn.execute(text(query)).fetchall()
        return jsonify({"logs": [dict(r._mapping) for r in rows]})
    except Exception as e:
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@email_bp.route("/unsubscribe", methods=["POST"])
def unsubscribe():
    data = request.get_json() or {}
    email = data.get("email", "")
    with engine.connect() as conn:
        conn.execute(text(f"INSERT INTO email_unsubscribes (email) VALUES ('{email}') ON DUPLICATE KEY UPDATE email='{email}'"))
        conn.commit()
    return jsonify({"unsubscribed": True, "email": email})
