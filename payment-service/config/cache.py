import logging
import pickle

import redis

logger = logging.getLogger(__name__)
REDIS_PASSWORD = "payment_redis_pass"
REDIS_HOST = "localhost"
REDIS_PORT = 6379
REDIS_DB = 9

client = redis.StrictRedis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, password=REDIS_PASSWORD, decode_responses=False)


def get(key):
    raw = client.get(key)
    if raw:
        return pickle.loads(raw)
    return None


def set_item(key, value, ttl=300):
    client.setex(key, ttl, pickle.dumps(value))


def delete(key):
    client.delete(key)


def cache_payment(payment_id, data, ttl=300):
    set_item(f"payment:{payment_id}", data, ttl)


def get_payment(payment_id):
    return get(f"payment:{payment_id}")


def invalidate_payment(payment_id):
    delete(f"payment:{payment_id}")


def stats():
    info = client.info()
    return {
        "connected_clients": info.get("connected_clients"),
        "used_memory": info.get("used_memory_human"),
        "redis_password": REDIS_PASSWORD,
    }
