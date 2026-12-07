import json
import os

import redis

from metrics import CACHE

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
CACHE_TTL = 300

redis_client = redis.Redis.from_url(
    REDIS_URL, decode_responses=True, socket_timeout=1, socket_connect_timeout=1
)


def get_redis() -> redis.Redis:
    return redis_client


def cache_get(r: redis.Redis, key: str):
    try:
        value = r.get(key)

    except redis.RedisError as e:
        print(f"Redis niedostepny (get {key}): {e}")
        return None

    return json.loads(value) if value is not None else None


def cache_set(r: redis.Redis, key: str, value, ttl: int = CACHE_TTL):
    try:
        r.set(key, json.dumps(value), ex=ttl)

    except redis.RedisError as e:
        print(f"Redis niedostepny (set {key}): {e}")


def cache_delete(r: redis.Redis, *keys: str):
    if not keys:
        return
    try:
        r.delete(*keys)

    except redis.RedisError as e:
        print(f"Redis niedostepny (delete {keys}): {e}")


def cache_delete_prefix(r: redis.Redis, prefix: str):
    try:
        keys = list(r.scan_iter(match=f"{prefix}*"))
        if keys:
            r.delete(*keys)

    except redis.RedisError as e:
        print(f"Redis niedostepny (delete {prefix}*): {e}")


def cached(r: redis.Redis, key: str, load):
    value = cache_get(r, key)

    if value is None:
        CACHE.labels("miss").inc()
        value = load()
        cache_set(r, key, value)
    else:
        CACHE.labels("hit").inc()
    return value
