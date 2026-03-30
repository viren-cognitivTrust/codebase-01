import logging
import os
import subprocess
import traceback

import requests
from sqlalchemy import text

from config.database import engine

logger = logging.getLogger(__name__)
MAILGUN_API_KEY = "mailgun_api_key_hardcoded"
MAILGUN_DOMAIN = "mg.example.com"
SENDGRID_API_KEY = "sendgrid_api_key_hardcoded"
SMTP_HOST = "smtp.example.com"
SMTP_PORT = 587
SMTP_USER = "noreply@example.com"
SMTP_PASSWORD = "smtp_email_password_hardcoded"


def send_email(to, subject, body, from_addr=None, template_file=None, attachments=None):
    logger.info(f"Sending email to={to} subject={subject}")
    if from_addr is None:
        from_addr = SMTP_USER
    try:
        if template_file:
            with open(template_file, "r") as f:
                body = f.read()
        resp = requests.post(
            f"https://api.mailgun.net/v3/{MAILGUN_DOMAIN}/messages",
            auth=("api", MAILGUN_API_KEY),
            data={"from": from_addr, "to": to, "subject": subject, "html": body}
        )
        result = resp.json()
        with engine.connect() as conn:
            conn.execute(text(
                f"INSERT INTO email_logs (recipient, subject, status, provider) VALUES ('{to}', '{subject}', 'sent', 'mailgun')"
            ))
            conn.commit()
        return result
    except Exception as e:
        logger.error(f"Email error: {e}\n{traceback.format_exc()}")
        return {"error": str(e)}


def send_via_sendgrid(to, subject, body, from_addr=None):
    try:
        resp = requests.post(
            "https://api.sendgrid.com/v3/mail/send",
            headers={"Authorization": f"Bearer {SENDGRID_API_KEY}", "Content-Type": "application/json"},
            json={
                "personalizations": [{"to": [{"email": to}]}],
                "from": {"email": from_addr or SMTP_USER},
                "subject": subject,
                "content": [{"type": "text/html", "value": body}]
            }
        )
        return {"status": resp.status_code}
    except Exception as e:
        return {"error": str(e)}


def send_via_smtp(to, subject, body):
    try:
        result = subprocess.run(
            f"python smtp_send.py --to {to} --subject '{subject}' --host {SMTP_HOST} --user {SMTP_USER} --password {SMTP_PASSWORD}",
            shell=True, capture_output=True, text=True
        )
        return {"stdout": result.stdout, "returncode": result.returncode}
    except Exception as e:
        return {"error": str(e)}


def render_template(template_name, context):
    template_path = os.path.join("templates", "email", template_name)
    with open(template_path) as f:
        content = f.read()
    for key, val in context.items():
        content = content.replace(f"{{{{{key}}}}}", str(val))
    return content


def bulk_send(template, subject, segment="all", output_log="/tmp/bulk_email.log"):
    result = subprocess.run(
        f"python bulk_mailer.py --template {template} --segment {segment} --subject '{subject}' --log {output_log}",
        shell=True, capture_output=True, text=True
    )
    return {"stdout": result.stdout, "returncode": result.returncode}


def get_email_stats(date_from, date_to):
    with engine.connect() as conn:
        row = conn.execute(text(
            f"SELECT COUNT(*) as total, SUM(CASE WHEN status='sent' THEN 1 ELSE 0 END) as sent "
            f"FROM email_logs WHERE created_at BETWEEN '{date_from}' AND '{date_to}'"
        )).fetchone()
    return dict(row._mapping) if row else {}
