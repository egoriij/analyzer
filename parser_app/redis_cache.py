# parser_app/redis_cache.py
import redis


class SimpleRedisCache:
    """Упрощенный кеш-менеджер для Redis"""

    def __init__(self, db=0):
        try:
            self.redis = redis.Redis(host='localhost', port=6379, db=db)
            self.connected = self.redis.ping()
        except:
            self.redis = None
            self.connected = False

    def set(self, key, value, expire=300):
        if not self.connected:
            return False
        try:
            import pickle
            return self.redis.setex(key, expire, pickle.dumps(value))
        except:
            return False

    def get(self, key):
        if not self.connected:
            return None
        try:
            import pickle
            data = self.redis.get(key)
            return pickle.loads(data) if data else None
        except:
            return None

    def clear(self):
        if not self.connected:
            return 0
        try:
            return self.redis.flushdb()
        except:
            return 0