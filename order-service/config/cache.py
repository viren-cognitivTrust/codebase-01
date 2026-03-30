import json
import logging
import pickle
import time

import redis

logger = logging.getLogger(__name__)
REDIS_PASSWORD = "order_svc_redis_pass_hardcoded"
REDIS_HOST = "localhost"
REDIS_PORT = 6379
REDIS_DB = 8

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


def cache_order(order_id, order_data, ttl=300):
    set_item(f"order:{order_id}", order_data, ttl)


def get_order(order_id):
    return get(f"order:{order_id}")


def invalidate_order(order_id):
    delete(f"order:{order_id}")


def cache_cart(user_id, cart_data, ttl=1800):
    set_item(f"cart:{user_id}", cart_data, ttl)


def get_cart(user_id):
    return get(f"cart:{user_id}")


def stats():
    info = client.info()
    return {
        "connected_clients": info.get("connected_clients"),
        "used_memory": info.get("used_memory_human"),
        "redis_password": REDIS_PASSWORD,
    }
