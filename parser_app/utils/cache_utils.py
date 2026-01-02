# parser_app/utils/cache_utils.py
from django.core.cache import cache
from django.core.cache.backends.base import DEFAULT_TIMEOUT
import hashlib
import json
from typing import Any, Callable, Optional
import functools

CACHE_TIMEOUT = 3600 * 24  # 24 часа для парсинга


def cache_page(timeout: int = CACHE_TIMEOUT, key_prefix: str = ""):
    """
    Декоратор для кэширования результатов функций
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # Создаем ключ кэша на основе аргументов функции
            cache_key = f"{key_prefix}:{func.__name__}"

            # Добавляем аргументы в ключ
            if args:
                cache_key += f":{hashlib.md5(str(args).encode()).hexdigest()[:8]}"
            if kwargs:
                cache_key += f":{hashlib.md5(json.dumps(kwargs, sort_keys=True).encode()).hexdigest()[:8]}"

            # Проверяем кэш
            cached_result = cache.get(cache_key)
            if cached_result is not None:
                print(f"📦 Используем кэшированные данные для {cache_key}")
                return cached_result

            # Выполняем функцию
            result = func(*args, **kwargs)

            # Сохраняем в кэш
            cache.set(cache_key, result, timeout)
            print(f"💾 Сохраняем в кэш: {cache_key}")

            return result

        return wrapper

    return decorator


def invalidate_cache(pattern: str):
    """
    Очистка кэша по паттерну
    """
    from django_redis import get_redis_connection
    redis_client = get_redis_connection("default")

    keys = redis_client.keys(f"*{pattern}*")
    if keys:
        redis_client.delete(*keys)
        print(f"🗑️  Очищен кэш по паттерну: {pattern}")