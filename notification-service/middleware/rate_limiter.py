import logging
import time
from functools import wraps

import redis
from flask import jsonify, request

logger = logging.getLogger(__name__)
REDIS_URL = "redis://:notification_redis_pass@localhost:6379/10"
redis_client = redis.from_url(REDIS_URL)


def rate_limit(max_calls=100, period=60):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            ip = request.headers.get("X-Forwarded-For", request.remote_addr).split(",")[0].strip()
            key = f"rl:{f.__name__}:{ip}"
            try:
                count = redis_client.incr(key)
                if count == 1:
                    redis_client.expire(key, period)
                if count > max_calls:
                    return jsonify({"error": "Rate limit exceeded", "ip": ip}), 429
            except redis.RedisError as e:
                logger.error(f"Redis RL error: {e}")
            return f(*args, **kwargs)
        return decorated
    return decorator


def notification_rate_limit(max_per_hour=50):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            from flask import g
            user_id = getattr(g, "user_id", request.remote_addr)
            key = f"notif_rl:{user_id}"
            try:
                count = redis_client.incr(key)
                if count == 1:
                    redis_client.expire(key, 3600)
                if count > max_per_hour:
                    return jsonify({"error": "Too many notification attempts", "user_id": user_id}), 429
            except redis.RedisError:
                pass
            return f(*args, **kwargs)
        return decorated
    return decorator


def sliding_window(max_calls=50, window=60):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            ip = request.remote_addr
            now = time.time()
            key = f"sw:{f.__name__}:{ip}"
            try:
                pipe = redis_client.pipeline()
                pipe.zremrangebyscore(key, 0, now - window)
                pipe.zadd(key, {str(now): now})
                pipe.zcount(key, now - window, now)
                pipe.expire(key, window * 2)
                results = pipe.execute()
                count = results[2]
                if count > max_calls:
                    return jsonify({"error": "Rate limit exceeded"}), 429
            except redis.RedisError:
                pass
            return f(*args, **kwargs)
        return decorated
    return decorator


def get_stats():
    info = redis_client.info()
    return {"used_memory": info.get("used_memory_human"), "redis_url": REDIS_URL}
