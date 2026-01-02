# parser_app/management/commands/parse_bs_nlp.py
from django.core.management.base import BaseCommand
from parser_app.parsers.hh_parser_bs_nlp import HHParserBS
from firebase_admin import firestore
from datetime import datetime
import firebase_admin
from firebase_admin import credentials
import json
import os
import hashlib
from collections import Counter
import redis
import pickle
from datetime import timedelta


class Command(BaseCommand):
    help = 'Парсинг вакансий с BeautifulSoup и NLP-анализом'

    def add_arguments(self, parser):
        parser.add_argument('--query', type=str, default='Python разработчик',
                            help="Поисковый запрос для вакансий")
        parser.add_argument('--pages', type=int, default=2,
                            help="Количество страниц для парсинга (макс 5)")
        parser.add_argument('--firebase', action='store_true',
                            help="Сохранить данные в Firebase")
        parser.add_argument('--analyze', action='store_true',
                            help="Показать детальный NLP-анализ")
        parser.add_argument('--export', type=str,
                            help="Экспорт данных в JSON файл")
        parser.add_argument('--area', type=int, default=1,
                            help="ID региона (1-Москва, 2-СПб, 113-Россия)")
        parser.add_argument('--use-cache', action='store_true',
                            help="Использовать Redis для кеширования")
        parser.add_argument('--cache-ttl', type=int, default=3600,
                            help="Время жизни кеша в секундах (по умолчанию 1 час)")
        parser.add_argument('--clear-cache', action='store_true',
                            help="Очистить кеш перед запуском")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.redis_client = None
        self.cache_enabled = False

    def init_redis(self):
        """Инициализация подключения к Redis"""
        try:
            self.redis_client = redis.Redis(
                host='localhost',
                port=6379,
                db=0,
                decode_responses=False,
                socket_connect_timeout=5
            )
            # Проверяем подключение
            self.redis_client.ping()
            self.cache_enabled = True
            self.stdout.write("✅ Redis подключен")
            return True
        except redis.ConnectionError as e:
            self.stderr.write(f"⚠️  Redis не доступен: {e}")
            self.stderr.write("   Запустите контейнер: docker start redis-analyzer")
            return False
        except Exception as e:
            self.stderr.write(f"⚠️  Ошибка Redis: {e}")
            return False

    def get_cache_key(self, query, pages, area):
        """Генерация ключа для кеша"""
        key_data = f"{query}_{pages}_{area}"
        return f"hh_parser:{hashlib.md5(key_data.encode()).hexdigest()}"

    def get_cached_data(self, cache_key):
        """Получение данных из кеша"""
        if not self.cache_enabled or not self.redis_client:
            return None

        try:
            cached = self.redis_client.get(cache_key)
            if cached:
                self.stdout.write("📦 Данные загружены из кеша Redis")
                return pickle.loads(cached)
        except Exception as e:
            self.stderr.write(f"⚠️  Ошибка чтения из кеша: {e}")
        return None

    def set_cache_data(self, cache_key, data, ttl):
        """Сохранение данных в кеш"""
        if not self.cache_enabled or not self.redis_client:
            return False

        try:
            serialized_data = pickle.dumps(data)
            self.redis_client.setex(cache_key, ttl, serialized_data)
            self.stdout.write(f"💾 Данные сохранены в кеш (TTL: {ttl} сек)")
            return True
        except Exception as e:
            self.stderr.write(f"⚠️  Ошибка записи в кеш: {e}")
            return False

    def clear_cache_pattern(self, pattern="hh_parser:*"):
        """Очистка кеша по шаблону"""
        if not self.cache_enabled or not self.redis_client:
            return 0

        try:
            keys = self.redis_client.keys(pattern)
            if keys:
                self.redis_client.delete(*keys)
                self.stdout.write(f"🗑️  Очищено ключей: {len(keys)}")
                return len(keys)
        except Exception as e:
            self.stderr.write(f"⚠️  Ошибка очистки кеша: {e}")
        return 0

    def handle(self, *args, **options):
        # Инициализация Redis если нужно
        if options['use_cache'] or options['clear_cache']:
            if not self.init_redis():
                if options['use_cache']:
                    self.stdout.write("📝 Продолжаем без кеширования...")

        # Очистка кеша если нужно
        if options['clear_cache'] and self.cache_enabled:
            cleared = self.clear_cache_pattern()
            if cleared == 0:
                self.stdout.write("🧹 Кеш уже пустой")

        # Генерация ключа кеша
        cache_key = self.get_cache_key(
            options['query'],
            options['pages'],
            options['area']
        )

        # Пробуем получить данные из кеша
        vacancies = None
        if options['use_cache'] and self.cache_enabled:
            vacancies = self.get_cached_data(cache_key)

        # Если нет в кеше или кеш отключен - парсим
        if not vacancies:
            parser = HHParserBS(command=self)
            self.stdout.write("🚀 Запуск парсера с BeautifulSoup и NLP-анализом...")
            self.stdout.write(f"🔍 Поиск: {options['query']}")
            self.stdout.write(f"📄 Страниц: {options['pages']}")
            self.stdout.write(f"📍 Регион: {options['area']}")

            if options['use_cache'] and self.cache_enabled:
                self.stdout.write("⚡ Кеширование: ВКЛЮЧЕНО")
            else:
                self.stdout.write("⚡ Кеширование: ВЫКЛЮЧЕНО")

            # Инициализация Firestore
            firebase_client = None
            if options['firebase']:
                try:
                    if not firebase_admin._apps:
                        # Пробуем разные пути к файлу
                        credential_files = [
                            'serviceAccountKey.json',
                            'firebase-credentials.json',
                            'firebase-core.json',
                            'firebase-key.json'
                        ]

                        cred_path = None
                        for file in credential_files:
                            if os.path.exists(file):
                                cred_path = file
                                break

                        if not cred_path:
                            self.stderr.write("❌ Не найден файл с ключами Firebase!")
                            self.stderr.write("   Создайте один из файлов:")
                            for file in credential_files:
                                self.stderr.write(f"   - {file}")
                            return

                        self.stdout.write(f"✅ Используем файл: {cred_path}")
                        cred = credentials.Certificate(cred_path)
                        firebase_admin.initialize_app(cred)

                    firebase_client = firestore.client()
                    self.stdout.write("✅ Firebase подключен")

                except Exception as e:
                    self.stderr.write(f"❌ Ошибка Firebase: {e}")
                    self.stderr.write("   Проверьте наличие файла с ключами Firebase")
                    return

            # Парсим вакансии
            self.stdout.write("\n🔍 Начинаем парсинг вакансий...")
            vacancies = parser.search_vacancies(
                query=options['query'],
                pages=min(options['pages'], 5),  # Ограничение страниц
                area=options['area']
            )

            if not vacancies:
                self.stdout.write("⚠️  Не найдено вакансий. Возможные причины:")
                self.stdout.write("   - Проблемы с подключением к HH.ru")
                self.stdout.write("   - Изменилась структура сайта")
                self.stdout.write("   - Нет вакансий по запросу")
                return

            # Сохраняем в кеш если включено
            if options['use_cache'] and self.cache_enabled and vacancies:
                self.set_cache_data(cache_key, vacancies, options['cache_ttl'])
        else:
            self.stdout.write("🚀 Используем данные из кеша Redis...")
            firebase_client = None
            if options['firebase']:
                self.stdout.write("⚠️  Firebase: данные из кеша, сохранение пропущено")

        saved_firebase = 0
        detailed_analysis = []

        # Сохраняем вакансии
        for i, vacancy in enumerate(vacancies, 1):
            try:
                self.stdout.write(f"\n{'=' * 60}")
                self.stdout.write(f"📋 Вакансия {i}/{len(vacancies)}")
                self.stdout.write(f"🏢 {vacancy.get('title', 'Без названия')}")
                self.stdout.write(f"💼 {vacancy.get('company', 'Не указана')}")
                self.stdout.write(f"💰 {vacancy.get('salary', 'Не указана')}")
                self.stdout.write(f"📍 {vacancy.get('city', 'Не указан')}")

                # NLP-анализ
                exp_level = vacancy.get('experience_level', 'Не определен')
                self.stdout.write(f"📊 Уровень: {exp_level}")

                skills = vacancy.get('skills', [])
                if skills:
                    self.stdout.write(f"🛠️  Навыки: {', '.join(skills[:5])}")
                    if len(skills) > 5:
                        self.stdout.write(f"     ... и еще {len(skills) - 5} навыков")

                tech_stack = vacancy.get('tech_stack', [])
                if tech_stack:
                    self.stdout.write(f"🧱 Стек: {', '.join(tech_stack)}")

                # Сохраняем в Firebase если подключен И если данные не из кеша
                if firebase_client and not (options['use_cache'] and self.cache_enabled):
                    try:
                        vacancy_data = {
                            'title': vacancy.get('title', ''),
                            'company': vacancy.get('company', ''),
                            'salary': vacancy.get('salary', ''),
                            'city': vacancy.get('city', ''),
                            'experience': vacancy.get('experience', ''),
                            'url': vacancy.get('url', ''),
                            'description': vacancy.get('description', ''),
                            'skills': skills,
                            'experience_level': exp_level,
                            'tech_stack': tech_stack,
                            'source': 'hh.ru',
                            'parsed_at': vacancy.get('parsed_at', datetime.now().isoformat()),
                            'published_at': datetime.now().isoformat(),
                            'nlp_analyzed': True
                        }

                        # Генерируем уникальный ID
                        doc_id = f"hh_{hashlib.md5((vacancy.get('title', '') + vacancy.get('company', '')).encode()).hexdigest()}"
                        firebase_client.collection('vacancies').document(doc_id).set(vacancy_data)
                        saved_firebase += 1
                        self.stdout.write("💾 Сохранено в Firebase")

                    except Exception as e:
                        self.stderr.write(f"❌ Ошибка сохранения в Firebase: {e}")
                elif firebase_client and options['use_cache']:
                    self.stdout.write("⚠️  Firebase: данные из кеша, сохранение пропущено")
                elif not firebase_client:
                    self.stdout.write("💾 Данные обработаны (Firebase не подключен)")

                # Собираем данные для анализа
                detailed_analysis.append({
                    'title': vacancy.get('title', ''),
                    'skills': skills,
                    'level': exp_level,
                    'stack': tech_stack,
                    'city': vacancy.get('city', ''),
                    'salary': vacancy.get('salary', '')
                })

            except Exception as e:
                self.stderr.write(f"❌ Ошибка обработки вакансии: {e}")

        # Выводим статистику
        self.stdout.write(f"\n{'=' * 60}")
        self.stdout.write("📊 СТАТИСТИКА ПАРСИНГА")
        self.stdout.write(f"{'=' * 60}")
        self.stdout.write(f"Всего вакансий: {len(vacancies)}")

        if saved_firebase:
            self.stdout.write(f"Сохранено в Firebase: {saved_firebase}")
        elif options['firebase']:
            if options['use_cache'] and self.cache_enabled:
                self.stdout.write("⚠️  Firebase: данные из кеша, сохранение не требуется")
            else:
                self.stdout.write("⚠️  Firebase: не подключен")

        # Детальный анализ рынка
        if detailed_analysis and options['analyze']:
            all_skills = []
            levels = {}
            stacks = {}
            cities = {}

            for item in detailed_analysis:
                all_skills.extend(item['skills'])
                levels[item['level']] = levels.get(item['level'], 0) + 1
                for stack in item['stack']:
                    stacks[stack] = stacks.get(stack, 0) + 1
                city = item['city']
                if city:
                    cities[city] = cities.get(city, 0) + 1

            # Топ навыков
            if all_skills:
                top_skills = Counter(all_skills).most_common(15)
                self.stdout.write(f"\n🔥 Топ-15 навыков:")
                for skill, count in top_skills:
                    self.stdout.write(f"  {skill}: {count}")

            if levels:
                self.stdout.write(f"\n📈 Распределение по уровням:")
                for level, count in sorted(levels.items(), key=lambda x: x[1], reverse=True):
                    self.stdout.write(f"  {level}: {count}")

            if stacks:
                self.stdout.write(f"\n🧱 Технологические стеки:")
                for stack, count in sorted(stacks.items(), key=lambda x: x[1], reverse=True):
                    self.stdout.write(f"  {stack}: {count}")

            if cities:
                self.stdout.write(f"\n📍 Распределение по городам:")
                for city, count in Counter(cities).most_common(10):
                    self.stdout.write(f"  {city}: {count}")

        # Экспорт в JSON
        if options.get('export'):
            try:
                with open(options['export'], 'w', encoding='utf-8') as f:
                    json.dump(vacancies, f, ensure_ascii=False, indent=2)
                self.stdout.write(f"\n💾 Экспорт в {options['export']} успешен")
            except Exception as e:
                self.stderr.write(f"❌ Ошибка экспорта: {e}")

        self.stdout.write(self.style.SUCCESS("\n🎉 Парсинг с NLP-анализом завершен!"))

        # Информация о кеше
        if self.cache_enabled and options['use_cache']:
            try:
                cache_info = self.redis_client.info('memory')
                used_memory = int(cache_info.get('used_memory', 0)) / (1024 * 1024)
                self.stdout.write(f"📊 Использовано памяти Redis: {used_memory:.2f} MB")
            except:
                pass