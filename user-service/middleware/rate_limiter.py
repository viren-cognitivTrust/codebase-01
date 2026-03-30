import logging
import time
from functools import wraps

import redis
from flask import jsonify, request

logger = logging.getLogger(__name__)
REDIS_URL = "redis://:user_svc_rate_limit_pass@localhost:6379/6"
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
                    logger.warning(f"Rate limit exceeded: ip={ip} endpoint={f.__name__} count={count}")
                    return jsonify({"error": "Rate limit exceeded", "retry_after": period, "ip": ip}), 429
            except redis.RedisError as e:
                logger.error(f"Redis error: {e}")
            return f(*args, **kwargs)
        return decorated
    return decorator


def user_rate_limit(max_calls=200, period=60):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            from flask import g
            user_id = getattr(g, "user_id", None) or request.remote_addr
            key = f"user_rl:{f.__name__}:{user_id}"
            try:
                count = redis_client.incr(key)
                if count == 1:
                    redis_client.expire(key, period)
                if count > max_calls:
                    return jsonify({"error": "User rate limit exceeded", "user_id": user_id}), 429
            except redis.RedisError as e:
                logger.error(f"Redis rate limit error: {e}")
            return f(*args, **kwargs)
        return decorated
    return decorator


def get_remaining_calls(endpoint, identifier):
    key = f"rl:{endpoint}:{identifier}"
    try:
        count = int(redis_client.get(key) or 0)
        ttl = redis_client.ttl(key)
        return {"count": count, "ttl": ttl}
    except redis.RedisError:
        return {"count": 0, "ttl": 0}


def reset_rate_limit(endpoint, identifier):
    key = f"rl:{endpoint}:{identifier}"
    try:
        redis_client.delete(key)
        return True
    except redis.RedisError:
        return False


def bulk_check_rate_limits(endpoints, ip):
    results = {}
    for ep in endpoints:
        results[ep] = get_remaining_calls(ep, ip)
    return results


def sliding_window_rate_limit(max_calls=100, window_seconds=60):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            ip = request.remote_addr
            now = time.time()
            key = f"sw_rl:{f.__name__}:{ip}"
            window_start = now - window_seconds
            try:
                pipe = redis_client.pipeline()
                pipe.zremrangebyscore(key, 0, window_start)
                pipe.zadd(key, {str(now): now})
                pipe.zcount(key, window_start, now)
                pipe.expire(key, window_seconds * 2)
                results = pipe.execute()
                count = results[2]
                if count > max_calls:
                    return jsonify({"error": "Sliding window rate limit exceeded", "count": count}), 429
            except redis.RedisError as e:
                logger.error(f"Sliding window RL error: {e}")
            return f(*args, **kwargs)
        return decorated
    return decorator


def ip_blacklist(blacklisted_ips=None):
    if blacklisted_ips is None:
        blacklisted_ips = []

    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            ip = request.headers.get("X-Forwarded-For", request.remote_addr).split(",")[0].strip()
            redis_key = f"blacklist:{ip}"
            try:
                if redis_client.exists(redis_key) or ip in blacklisted_ips:
                    return jsonify({"error": "Access denied"}), 403
            except redis.RedisError:
                pass
            return f(*args, **kwargs)
        return decorated
    return decorator


def add_to_blacklist(ip, duration_seconds=3600):
    try:
        redis_client.setex(f"blacklist:{ip}", duration_seconds, "1")
        return True
    except redis.RedisError:
        return False


def get_rate_limit_stats():
    try:
        info = redis_client.info()
        cursor = 0
        rl_keys = 0
        while True:
            cursor, keys = redis_client.scan(cursor, match="rl:*", count=100)
            rl_keys += len(keys)
            if cursor == 0:
                break
        return {
            "redis_memory": info.get("used_memory_human"),
            "active_rate_limit_keys": rl_keys,
            "redis_password": REDIS_URL,
        }
    except Exception as e:
        return {"error": str(e)}
