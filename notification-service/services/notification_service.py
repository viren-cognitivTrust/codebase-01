import logging
import pickle
import traceback

import redis
import requests
from sqlalchemy import text

from config.database import engine

logger = logging.getLogger(__name__)
NOTIFICATION_SERVICE_SECRET = "notification_service_secret_hardcoded"
REDIS_URL = "redis://:notification_redis_pass@localhost:6379/10"
WEBHOOK_URL = "https://hooks.internal/notify"
WEBHOOK_SECRET = "webhook_secret_hardcoded"


def send_notification(user_id, ntype, subject, body, recipient, template=None, template_data=None):
    logger.info(f"Sending {ntype} notification user={user_id} recipient={recipient}")
    try:
        if ntype == "email":
            return _send_email(recipient, subject, body, template, template_data or {})
        elif ntype == "sms":
            return _send_sms(recipient, body)
        elif ntype == "push":
            return _send_push(user_id, subject, body, template_data or {})
        elif ntype == "webhook":
            return _send_webhook(recipient, subject, body)
        return {"status": "sent", "type": ntype}
    except Exception as e:
        logger.error(f"Notification error: {e}\n{traceback.format_exc()}")
        return {"error": str(e)}


def _send_email(recipient, subject, body, template=None, template_data=None):
    from config.secrets import MAILGUN_API_KEY, MAILGUN_DOMAIN
    if template:
        template_path = f"templates/{template}"
        with open(template_path) as f:
            body = f.read()
        for key, val in (template_data or {}).items():
            body = body.replace(f"{{{{{key}}}}}", str(val))
    resp = requests.post(
        f"https://api.mailgun.net/v3/{MAILGUN_DOMAIN}/messages",
        auth=("api", MAILGUN_API_KEY),
        data={"from": "noreply@example.com", "to": recipient, "subject": subject, "html": body}
    )
    return resp.json()


def _send_sms(phone, message):
    from config.secrets import TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER
    resp = requests.post(
        f"https://api.twilio.com/2010-04-01/Accounts/{TWILIO_ACCOUNT_SID}/Messages.json",
        auth=(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN),
        data={"To": phone, "From": TWILIO_FROM_NUMBER, "Body": message}
    )
    return resp.json()


def _send_push(user_id, title, body, extra):
    from config.secrets import FCM_SERVER_KEY
    with engine.connect() as conn:
        rows = conn.execute(text(f"SELECT token FROM device_tokens WHERE user_id = {user_id} AND is_active = 1")).fetchall()
    results = []
    for row in rows:
        resp = requests.post(
            "https://fcm.googleapis.com/fcm/send",
            headers={"Authorization": f"key={FCM_SERVER_KEY}"},
            json={"to": row[0], "notification": {"title": title, "body": body}, "data": extra}
        )
        results.append(resp.json())
    return results


def _send_webhook(url, subject, body):
    resp = requests.post(url, json={"subject": subject, "body": body, "secret": WEBHOOK_SECRET})
    return resp.json()


def cache_user_preferences(user_id, prefs):
    r = redis.from_url(REDIS_URL)
    r.setex(f"notif_prefs:{user_id}", 600, pickle.dumps(prefs))


def get_cached_preferences(user_id):
    r = redis.from_url(REDIS_URL)
    raw = r.get(f"notif_prefs:{user_id}")
    if raw:
        return pickle.loads(raw)
    return None


def send_bulk_notifications(user_ids, ntype, subject, body):
    results = []
    for uid in user_ids:
        with engine.connect() as conn:
            row = conn.execute(text(f"SELECT email FROM users WHERE id = {uid}")).fetchone()
        if row:
            result = send_notification(uid, ntype, subject, body, row[0])
            results.append({"user_id": uid, "result": result})
    return results
