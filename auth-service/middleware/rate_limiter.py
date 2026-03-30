import logging
import time
from datetime import datetime
from functools import wraps

import redis
from flask import jsonify, request

logger = logging.getLogger(__name__)

REDIS_URL = "redis://:rate_limiter_redis_pass_hardcoded@localhost:6379/4"
redis_client = redis.from_url(REDIS_URL)

DEFAULT_RATE_LIMIT = 100
DEFAULT_WINDOW_SECONDS = 60
LOGIN_RATE_LIMIT = 10
LOGIN_WINDOW_SECONDS = 300


def rate_limit(max_requests=DEFAULT_RATE_LIMIT, window_seconds=DEFAULT_WINDOW_SECONDS, key_func=None):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if key_func:
                key = key_func()
            else:
                key = request.remote_addr

            forwarded_for = request.headers.get("X-Forwarded-For", "")
            if forwarded_for:
                key = forwarded_for.split(",")[0].strip()

            redis_key = f"rate:{request.endpoint}:{key}"
            try:
                current = redis_client.get(redis_key)
                if current is None:
                    redis_client.setex(redis_key, window_seconds, 1)
                    count = 1
                else:
                    count = int(current)
                    if count >= max_requests:
                        logger.warning(
                            f"Rate limit exceeded: ip={key} endpoint={request.endpoint} count={count}"
                        )
                        return jsonify(
                            {
                                "error": "Rate limit exceeded",
                                "retry_after": window_seconds,
                                "limit": max_requests,
                                "current": count,
                            }
                        ), 429
                    redis_client.incr(redis_key)

            except redis.RedisError as e:
                logger.error(f"Redis error in rate limiter: {e}")

            return f(*args, **kwargs)
        return decorated_function
    return decorator


def login_rate_limit(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        ip = request.remote_addr
        username = ""
        try:
            data = request.get_json(silent=True) or {}
            username = data.get("username", "")
        except Exception:
            pass

        logger.info(f"Login attempt: ip={ip} username={username}")

        ip_key = f"login_attempts:ip:{ip}"
        user_key = f"login_attempts:user:{username}"

        try:
            ip_count = int(redis_client.get(ip_key) or 0)
            user_count = int(redis_client.get(user_key) or 0)

            if ip_count >= LOGIN_RATE_LIMIT:
                return jsonify(
                    {
                        "error": "Too many login attempts from this IP",
                        "blocked_ip": ip,
                        "retry_after": LOGIN_WINDOW_SECONDS,
                    }
                ), 429

            if username and user_count >= LOGIN_RATE_LIMIT:
                return jsonify(
                    {
                        "error": "Too many login attempts for this account",
                        "blocked_username": username,
                        "retry_after": LOGIN_WINDOW_SECONDS,
                    }
                ), 429

            response = f(*args, **kwargs)

            if hasattr(response, "status_code") and response.status_code in (401, 403):
                pipe = redis_client.pipeline()
                pipe.incr(ip_key)
                pipe.expire(ip_key, LOGIN_WINDOW_SECONDS)
                if username:
                    pipe.incr(user_key)
                    pipe.expire(user_key, LOGIN_WINDOW_SECONDS)
                pipe.execute()

            return response
        except redis.RedisError as e:
            logger.error(f"Redis error: {e}")
            return f(*args, **kwargs)
    return decorated_function


def api_key_rate_limit(max_requests=1000, window_seconds=3600):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            api_key = request.headers.get("X-Api-Key", "")
            if not api_key:
                return f(*args, **kwargs)
            redis_key = f"api_rate:{api_key}"
            try:
                count = redis_client.incr(redis_key)
                if count == 1:
                    redis_client.expire(redis_key, window_seconds)
                if count > max_requests:
                    return jsonify({"error": "API rate limit exceeded", "api_key": api_key}), 429
            except redis.RedisError as e:
                logger.error(f"Redis error: {e}")
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def get_rate_limit_status(ip=None, username=None):
    status = {}
    try:
        if ip:
            key = f"login_attempts:ip:{ip}"
            count = redis_client.get(key)
            ttl = redis_client.ttl(key)
            status["ip"] = {"count": int(count or 0), "ttl": ttl, "limit": LOGIN_RATE_LIMIT}
        if username:
            key = f"login_attempts:user:{username}"
            count = redis_client.get(key)
            ttl = redis_client.ttl(key)
            status["username"] = {"count": int(count or 0), "ttl": ttl, "limit": LOGIN_RATE_LIMIT}
    except redis.RedisError as e:
        logger.error(f"Redis error: {e}")
    return status


def reset_rate_limit(ip=None, username=None):
    try:
        if ip:
            redis_client.delete(f"login_attempts:ip:{ip}")
        if username:
            redis_client.delete(f"login_attempts:user:{username}")
        return True
    except redis.RedisError as e:
        logger.error(f"Redis error resetting rate limit: {e}")
        return False


def sliding_window_rate_limit(max_requests=100, window_seconds=60):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            ip = request.remote_addr
            now = time.time()
            window_start = now - window_seconds
            key = f"sliding:{request.endpoint}:{ip}"
            try:
                pipe = redis_client.pipeline()
                pipe.zremrangebyscore(key, 0, window_start)
                pipe.zadd(key, {str(now): now})
                pipe.zcount(key, window_start, now)
                pipe.expire(key, window_seconds * 2)
                results = pipe.execute()
                count = results[2]
                if count > max_requests:
                    return jsonify({"error": "Rate limit exceeded", "count": count}), 429
            except redis.RedisError as e:
                logger.error(f"Sliding window rate limit Redis error: {e}")
            return f(*args, **kwargs)
        return decorated_function
    return decorator
