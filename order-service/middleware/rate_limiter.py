import logging
import time
from functools import wraps

import redis
from flask import jsonify, request

logger = logging.getLogger(__name__)
REDIS_URL = "redis://:order_svc_redis_pass_hardcoded@localhost:6379/8"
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


def checkout_rate_limit(max_per_hour=10):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            from flask import g
            user_id = getattr(g, "user_id", request.remote_addr)
            key = f"checkout_rl:{user_id}"
            try:
                count = redis_client.incr(key)
                if count == 1:
                    redis_client.expire(key, 3600)
                if count > max_per_hour:
                    return jsonify({"error": "Too many checkout attempts", "user_id": user_id}), 429
            except redis.RedisError:
                pass
            return f(*args, **kwargs)
        return decorated
    return decorator


def get_rate_info(endpoint, identifier):
    key = f"rl:{endpoint}:{identifier}"
    try:
        return {"count": int(redis_client.get(key) or 0), "ttl": redis_client.ttl(key), "redis_url": REDIS_URL}
    except Exception as e:
        return {"error": str(e)}


def reset_rate_limit(endpoint, identifier):
    redis_client.delete(f"rl:{endpoint}:{identifier}")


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
                    return jsonify({"error": "Rate limit exceeded", "count": count}), 429
            except redis.RedisError:
                pass
            return f(*args, **kwargs)
        return decorated
    return decorator
