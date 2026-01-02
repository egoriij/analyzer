# parser_app/management/commands/cache_simple.py
from django.core.management.base import BaseCommand
from parser_app.redis_cache import SimpleRedisCache
import json
import time


class Command(BaseCommand):
    help = 'Управление Redis кешем проекта'

    def add_arguments(self, parser):
        parser.add_argument('--test', action='store_true', help='Тест работы кеша')
        parser.add_argument('--stats', action='store_true', help='Показать статистику кеша')
        parser.add_argument('--clear', action='store_true', help='Очистить весь кеш')
        parser.add_argument('--clear-pattern', type=str, help='Очистить кеш по шаблону')
        parser.add_argument('--set', type=str, help='Записать значение (формат: key:value)')
        parser.add_argument('--set-json', type=str, help='Записать JSON значение (формат: key:json_string)')
        parser.add_argument('--get', type=str, help='Получить значение по ключу')
        parser.add_argument('--list', action='store_true', help='Показать все ключи в кеше')
        parser.add_argument('--list-pattern', type=str, help='Показать ключи по шаблону')
        parser.add_argument('--delete', type=str, help='Удалить конкретный ключ')
        parser.add_argument('--hh-cache', action='store_true', help='Показать статистику кеша HH парсера')
        parser.add_argument('--clear-hh', action='store_true', help='Очистить кеш HH парсера')

    def handle(self, *args, **options):
        cache = SimpleRedisCache()

        # Тест работы кеша
        if options['test']:
            self.stdout.write(self.style.HTTP_INFO("🧪 Тестируем работу Redis кеша..."))
            self.stdout.write("-" * 50)

            if cache.test():
                self.stdout.write(self.style.SUCCESS("✅ Все тесты пройдены успешно!"))
            else:
                self.stdout.write(self.style.ERROR("❌ Тесты не пройдены"))

            self.stdout.write("-" * 50)
            stats = cache.stats()
            if stats['connected']:
                self.stdout.write(f"📊 Ключей в кеше: {stats['keys_count']}")
            return

        # Показать статистику
        elif options['stats']:
            self.stdout.write(self.style.HTTP_INFO("📊 Статистика Redis кеша:"))
            self.stdout.write("-" * 50)

            stats = cache.stats()
            if stats['connected']:
                self.stdout.write(f"✅ Подключение: установлено")
                self.stdout.write(f"🔑 Всего ключей: {stats['keys_count']}")

                if stats.get('keys'):
                    self.stdout.write("\n📋 Примеры ключей:")
                    for key in stats['keys'][:15]:  # Показываем первые 15
                        self.stdout.write(f"  • {key}")
                    if len(stats['keys']) > 15:
                        self.stdout.write(f"  ... и еще {len(stats['keys']) - 15} ключей")

                # Покажем использование по префиксам
                prefixes = {
                    'hh_search': 'Поисковые запросы HH',
                    'hh_vacancy': 'Детали вакансий HH',
                    'stats': 'Статистика',
                    'test': 'Тестовые данные'
                }

                self.stdout.write("\n📁 Распределение по типам:")
                for prefix, description in prefixes.items():
                    try:
                        pattern = f'analyzer:{prefix}:*'
                        keys = cache.redis.keys(pattern.encode('utf-8'))
                        if keys:
                            self.stdout.write(f"  {prefix}: {len(keys)} ключей ({description})")
                    except:
                        pass

            else:
                self.stdout.write(self.style.ERROR("❌ Redis не подключен"))
                self.stdout.write("Проверьте:")
                self.stdout.write("  1. Запущен ли Docker контейнер с Redis")
                self.stdout.write("  2. Команда: docker ps --filter name=redis")
                self.stdout.write("  3. Порт 6379 должен быть открыт")
            return

        # Очистить весь кеш
        elif options['clear']:
            self.stdout.write(self.style.WARNING("⚠️  Вы уверены, что хотите очистить ВЕСЬ кеш?"))
            confirm = input("Введите 'yes' для подтверждения: ")
            if confirm.lower() == 'yes':
                count = cache.clear()
                self.stdout.write(self.style.SUCCESS(f"✅ Очищено ключей: {count}"))
            else:
                self.stdout.write("❌ Отменено")
            return

        # Очистить по шаблону
        elif options['clear_pattern']:
            pattern = options['clear_pattern']
            self.stdout.write(f"🧹 Очищаем кеш по шаблону: '{pattern}'")
            count = cache.clear_by_pattern(pattern)
            self.stdout.write(self.style.SUCCESS(f"✅ Очищено ключей: {count}"))
            return

        # Очистить кеш HH парсера
        elif options['clear_hh']:
            self.stdout.write("🧹 Очищаем кеш HH парсера...")
            count1 = cache.clear_by_pattern('hh_search:*')
            count2 = cache.clear_by_pattern('hh_vacancy:*')
            count3 = cache.clear_by_pattern('hh_popular_skills:*')
            total = count1 + count2 + count3
            self.stdout.write(self.style.SUCCESS(f"✅ Очищено ключей HH парсера: {total}"))
            self.stdout.write(f"  • Поисковые запросы: {count1}")
            self.stdout.write(f"  • Детали вакансий: {count2}")
            self.stdout.write(f"  • Популярные навыки: {count3}")
            return

        # Показать статистику кеша HH
        elif options['hh_cache']:
            self.stdout.write(self.style.HTTP_INFO("📊 Статистика кеша HH парсера:"))
            self.stdout.write("-" * 50)

            patterns = {
                'hh_search:*': 'Поисковые запросы',
                'hh_vacancy:*': 'Детали вакансий',
                'hh_popular_skills:*': 'Популярные навыки'
            }

            total_count = 0
            for pattern, description in patterns.items():
                try:
                    keys = cache.redis.keys(f'analyzer:{pattern}'.encode('utf-8'))
                    count = len(keys)
                    total_count += count

                    if count > 0:
                        self.stdout.write(f"🔍 {description}:")
                        self.stdout.write(f"  Ключей: {count}")

                        # Покажем примеры ключей
                        if count <= 5:
                            for key in keys:
                                key_str = key.decode('utf-8').replace('analyzer:', '', 1)
                                self.stdout.write(f"    • {key_str}")
                        else:
                            # Для первых 3 ключей
                            for key in keys[:3]:
                                key_str = key.decode('utf-8').replace('analyzer:', '', 1)
                                self.stdout.write(f"    • {key_str}")
                            self.stdout.write(f"    • ... и еще {count - 3} ключей")

                        self.stdout.write("")
                except Exception as e:
                    self.stdout.write(self.style.WARNING(f"⚠️  Ошибка для {pattern}: {e}"))

            self.stdout.write(f"📈 Всего ключей HH парсера: {total_count}")
            return

        # Записать простое значение
        elif options['set']:
            try:
                key, value = options['set'].split(':', 1)
                if cache.set(key, value, expire=300):
                    self.stdout.write(self.style.SUCCESS(f"✅ Записано: {key} → {value}"))
                    self.stdout.write(f"⏱️  Истечет через: 5 минут")
                else:
                    self.stdout.write(self.style.ERROR("❌ Ошибка записи"))
            except ValueError:
                self.stdout.write(self.style.ERROR("❌ Неверный формат. Используйте: --set key:value"))
            return

        # Записать JSON значение
        elif options['set_json']:
            try:
                key, json_str = options['set_json'].split(':', 1)
                value = json.loads(json_str)
                if cache.set(key, value, expire=300):
                    self.stdout.write(self.style.SUCCESS(f"✅ Записан JSON: {key}"))
                    self.stdout.write(f"📝 Значение: {json.dumps(value, indent=2, ensure_ascii=False)}")
                else:
                    self.stdout.write(self.style.ERROR("❌ Ошибка записи JSON"))
            except ValueError:
                self.stdout.write(
                    self.style.ERROR("❌ Неверный формат. Используйте: --set-json key:{\"data\": \"value\"}"))
            except json.JSONDecodeError:
                self.stdout.write(self.style.ERROR("❌ Неверный JSON формат"))
            return

        # Получить значение
        elif options['get']:
            key = options['get']
            value = cache.get(key)

            if value is not None:
                self.stdout.write(self.style.SUCCESS(f"✅ Значение для ключа '{key}':"))

                # Красиво форматируем вывод в зависимости от типа
                if isinstance(value, dict) or isinstance(value, list):
                    try:
                        output = json.dumps(value, indent=2, ensure_ascii=False)
                        self.stdout.write(output)
                    except:
                        self.stdout.write(str(value))
                else:
                    self.stdout.write(str(value))
            else:
                self.stdout.write(self.style.WARNING(f"⚠️  Ключ '{key}' не найден в кеше"))
            return

        # Удалить ключ
        elif options['delete']:
            key = options['delete']
            if cache.delete(key):
                self.stdout.write(self.style.SUCCESS(f"✅ Ключ '{key}' удален"))
            else:
                self.stdout.write(self.style.WARNING(f"⚠️  Ключ '{key}' не найден или ошибка удаления"))
            return

        # Показать все ключи
        elif options['list']:
            stats = cache.stats()
            if not stats['connected']:
                self.stdout.write(self.style.ERROR("❌ Redis не подключен"))
                return

            self.stdout.write(self.style.HTTP_INFO("📋 Все ключи в кеше:"))
            self.stdout.write("-" * 50)

            if stats.get('keys'):
                for i, key in enumerate(stats['keys'], 1):
                    # Получаем значение для показа типа данных
                    value = cache.get(key)
                    value_type = type(value).__name__

                    self.stdout.write(f"{i:3d}. {key}")
                    self.stdout.write(f"     📦 Тип: {value_type}")

                    # Показываем превью значения
                    if isinstance(value, str):
                        if len(value) > 50:
                            self.stdout.write(f"     📝 Значение: {value[:50]}...")
                        else:
                            self.stdout.write(f"     📝 Значение: {value}")
                    elif isinstance(value, (dict, list)):
                        self.stdout.write(f"     📝 Размер: {len(value)} элементов")

                    self.stdout.write("")
            else:
                self.stdout.write("📭 Кеш пуст")
            return

        # Показать ключи по шаблону
        elif options['list_pattern']:
            pattern = options['list_pattern']
            self.stdout.write(f"🔍 Ключи по шаблону '{pattern}':")
            self.stdout.write("-" * 50)

            try:
                # Получаем ключи по шаблону
                full_pattern = f'analyzer:{pattern}*'
                keys_bytes = cache.redis.keys(full_pattern.encode('utf-8'))

                if keys_bytes:
                    keys = [k.decode('utf-8').replace('analyzer:', '', 1) for k in keys_bytes]

                    for i, key in enumerate(keys, 1):
                        value = cache.get(key)
                        value_type = type(value).__name__

                        self.stdout.write(f"{i:3d}. {key}")
                        self.stdout.write(f"     📦 Тип: {value_type}")

                        # Показываем размер для коллекций
                        if isinstance(value, (list, dict)):
                            self.stdout.write(f"     📊 Размер: {len(value)} элементов")

                        # Для строк показываем начало
                        elif isinstance(value, str):
                            if len(value) > 30:
                                self.stdout.write(f"     📝 Начало: {value[:30]}...")

                        self.stdout.write("")

                    self.stdout.write(f"📈 Найдено ключей: {len(keys)}")
                else:
                    self.stdout.write("📭 Ключи не найдены")

            except Exception as e:
                self.stdout.write(self.style.ERROR(f"❌ Ошибка: {e}"))
            return

        # Если никаких аргументов не передано, показываем справку
        else:
            self.stdout.write(self.style.HTTP_INFO("🛠️  Управление Redis кешем проекта"))
            self.stdout.write("=" * 50)
            self.stdout.write("")
            self.stdout.write(self.style.HTTP_INFO("Основные команды:"))
            self.stdout.write("  --test                    Тест работы кеша")
            self.stdout.write("  --stats                   Показать статистику кеша")
            self.stdout.write("  --list                    Показать все ключи")
            self.stdout.write("  --list-pattern PATTERN    Показать ключи по шаблону")
            self.stdout.write("")
            self.stdout.write(self.style.HTTP_INFO("Операции с данными:"))
            self.stdout.write("  --set key:value           Записать строковое значение")
            self.stdout.write("  --set-json key:json       Записать JSON значение")
            self.stdout.write("  --get key                 Получить значение")
            self.stdout.write("  --delete key              Удалить ключ")
            self.stdout.write("")
            self.stdout.write(self.style.HTTP_INFO("Очистка кеша:"))
            self.stdout.write("  --clear                   Очистить ВЕСЬ кеш (требует подтверждения)")
            self.stdout.write("  --clear-pattern PATTERN   Очистить по шаблону")
            self.stdout.write("  --clear-hh                Очистить кеш HH парсера")
            self.stdout.write("")
            self.stdout.write(self.style.HTTP_INFO("Специальные команды:"))
            self.stdout.write("  --hh-cache                Статистика кеша HH парсера")
            self.stdout.write("")
            self.stdout.write("=" * 50)
            self.stdout.write("📝 Примеры использования:")
            self.stdout.write("  python manage.py cache_simple --test")
            self.stdout.write("  python manage.py cache_simple --stats")
            self.stdout.write("  python manage.py cache_simple --set test_key:test_value")
            self.stdout.write("  python manage.py cache_simple --get test_key")
            self.stdout.write("  python manage.py cache_simple --list-pattern hh_search")
            self.stdout.write("  python manage.py cache_simple --clear-hh")


# Дополнительная функция для использования в других местах
def get_cache_stats():
    """Получить статистику кеша для API или views"""
    cache = SimpleRedisCache()
    stats = cache.stats()

    # Дополнительная информация о кеше HH
    hh_patterns = ['hh_search:*', 'hh_vacancy:*', 'hh_popular_skills:*']
    hh_stats = {}

    for pattern in hh_patterns:
        try:
            keys = cache.redis.keys(f'analyzer:{pattern}'.encode('utf-8'))
            hh_stats[pattern.replace(':*', '')] = len(keys)
        except:
            hh_stats[pattern.replace(':*', '')] = 0

    return {
        'redis_connected': stats['connected'],
        'total_keys': stats['keys_count'],
        'hh_cache_stats': hh_stats,
        'sample_keys': stats.get('keys', [])[:10]
    }