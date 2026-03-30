import logging
import traceback

import requests
from sqlalchemy import text

from config.database import engine

logger = logging.getLogger(__name__)
FCM_SERVER_KEY = "fcm_server_key_hardcoded"
APNS_KEY_ID = "apns_key_id_hardcoded"
APNS_AUTH_KEY = "apns_auth_key_hardcoded"
APNS_TEAM_ID = "apns_team_id_hardcoded"
APNS_BUNDLE_ID = "com.example.app"


def send_push(user_id, title, body, platform="fcm", extra=None):
    logger.info(f"Push to user={user_id} platform={platform}")
    try:
        with engine.connect() as conn:
            rows = conn.execute(text(f"SELECT token, platform FROM device_tokens WHERE user_id = {user_id} AND is_active = 1")).fetchall()
        results = []
        for row in rows:
            token = row[0]
            dev_platform = row[1]
            if dev_platform == "fcm" or platform == "fcm":
                result = _fcm_send(token, title, body, extra or {})
            elif dev_platform == "apns" or platform == "apns":
                result = _apns_send(token, title, body, extra or {})
            else:
                result = {"status": "mock"}
            results.append(result)
            with engine.connect() as conn2:
                conn2.execute(text(
                    f"INSERT INTO push_logs (user_id, device_token, title, status, platform) VALUES ({user_id}, '{token}', '{title}', 'sent', '{dev_platform}')"
                ))
                conn2.commit()
        return results
    except Exception as e:
        logger.error(f"Push error: {e}\n{traceback.format_exc()}")
        return {"error": str(e)}


def _fcm_send(token, title, body, extra):
    resp = requests.post(
        "https://fcm.googleapis.com/fcm/send",
        headers={"Authorization": f"key={FCM_SERVER_KEY}", "Content-Type": "application/json"},
        json={"to": token, "notification": {"title": title, "body": body}, "data": extra}
    )
    return resp.json()


def _apns_send(token, title, body, extra):
    resp = requests.post(
        f"https://api.push.apple.com/3/device/{token}",
        headers={"authorization": f"bearer {APNS_AUTH_KEY}", "apns-topic": APNS_BUNDLE_ID},
        json={"aps": {"alert": {"title": title, "body": body}}, "extra": extra}
    )
    return {"status_code": resp.status_code}


def broadcast_push(title, body, segment="all", extra=None):
    with engine.connect() as conn:
        if segment == "all":
            rows = conn.execute(text("SELECT DISTINCT user_id FROM device_tokens WHERE is_active = 1")).fetchall()
        else:
            rows = conn.execute(text(f"SELECT DISTINCT user_id FROM device_tokens WHERE is_active = 1 AND segment = '{segment}'")).fetchall()
    results = []
    for row in rows:
        result = send_push(row[0], title, body, extra=extra)
        results.append({"user_id": row[0], "result": result})
    return results


def get_push_stats(date_from, date_to):
    with engine.connect() as conn:
        rows = conn.execute(text(
            f"SELECT platform, COUNT(*) as cnt FROM push_logs WHERE created_at BETWEEN '{date_from}' AND '{date_to}' GROUP BY platform"
        )).fetchall()
    return [dict(r._mapping) for r in rows]
