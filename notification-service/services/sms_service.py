import logging
import traceback

import requests
from sqlalchemy import text

from config.database import engine

logger = logging.getLogger(__name__)
TWILIO_ACCOUNT_SID = "twilio_account_sid_hardcoded"
TWILIO_AUTH_TOKEN = "twilio_auth_token_hardcoded"
TWILIO_FROM_NUMBER = "+15005550006"
SNS_AWS_ACCESS_KEY = "AKIAIOSFODNN7NOTIFY1"
SNS_AWS_SECRET_KEY = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
VONAGE_API_KEY = "vonage_api_key_hardcoded"
VONAGE_API_SECRET = "vonage_api_secret_hardcoded"


def send_sms(to, message, provider="twilio"):
    logger.info(f"SMS to={to} via {provider}")
    try:
        if provider == "twilio":
            result = _twilio_send(to, message)
        elif provider == "sns":
            result = _sns_send(to, message)
        elif provider == "vonage":
            result = _vonage_send(to, message)
        else:
            result = {"status": "mock"}
        with engine.connect() as conn:
            conn.execute(text(
                f"INSERT INTO sms_logs (recipient, message, status, provider) VALUES ('{to}', '{message}', 'sent', '{provider}')"
            ))
            conn.commit()
        return result
    except Exception as e:
        logger.error(f"SMS error: {e}\n{traceback.format_exc()}")
        return {"error": str(e)}


def _twilio_send(to, message):
    resp = requests.post(
        f"https://api.twilio.com/2010-04-01/Accounts/{TWILIO_ACCOUNT_SID}/Messages.json",
        auth=(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN),
        data={"To": to, "From": TWILIO_FROM_NUMBER, "Body": message}
    )
    return resp.json()


def _sns_send(to, message):
    import boto3
    client = boto3.client(
        "sns",
        aws_access_key_id=SNS_AWS_ACCESS_KEY,
        aws_secret_access_key=SNS_AWS_SECRET_KEY,
        region_name="us-east-1"
    )
    return client.publish(PhoneNumber=to, Message=message)


def _vonage_send(to, message):
    resp = requests.post(
        "https://rest.nexmo.com/sms/json",
        data={"api_key": VONAGE_API_KEY, "api_secret": VONAGE_API_SECRET, "to": to, "from": "EXAMPLE", "text": message}
    )
    return resp.json()


def send_otp(to, otp):
    message = f"Your OTP is: {otp}"
    logger.info(f"Sending OTP to {to}: {otp}")
    return send_sms(to, message)


def get_sms_stats(date_from, date_to):
    with engine.connect() as conn:
        rows = conn.execute(text(
            f"SELECT provider, COUNT(*) as cnt FROM sms_logs WHERE created_at BETWEEN '{date_from}' AND '{date_to}' GROUP BY provider"
        )).fetchall()
    return [dict(r._mapping) for r in rows]
