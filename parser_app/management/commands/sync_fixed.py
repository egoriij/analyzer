# parser_app/management/commands/sync_fixed.py
from django.core.management.base import BaseCommand
import requests
from datetime import datetime, timedelta
from parser_app.firebase_manager import get_firebase_manager, is_firebase_available
import time


class FixedHHParser:
    """Упрощенный рабочий парсер"""

    BASE_URL = "https://api.hh.ru"

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'IT-Vacancy-Analyzer/1.0',
            'Accept': 'application/json'
        })

    def search_vacancies(self, search_text="", per_page=100):
        """Простой поиск вакансий"""
        params = {
            'text': search_text,
            'per_page': per_page,
            'page': 0,
            'search_field': 'name'
        }

        try:
            response = self.session.get(
                f"{self.BASE_URL}/vacancies",
                params=params,
                timeout=30
            )
            response.raise_for_status()
            data = response.json()
            return data.get('items', [])
        except Exception as e:
            print(f"Ошибка: {e}")
            return []


class Command(BaseCommand):
    help = 'Исправленная синхронизация с Firebase'

    def handle(self, *args, **options):
        if not is_firebase_available():
            self.stdout.write("❌ Firebase не доступен")
            return

        fb_manager = get_firebase_manager()
        parser = FixedHHParser()

        self.stdout.write("🔄 Начинаем синхронизацию...")

        # Простые IT запросы
        queries = [
            "Python разработчик",
            "JavaScript разработчик",
            "Java разработчик"
        ]

        for query in queries:
            self.stdout.write(f"🔍 Ищем: {query}")
            vacancies = parser.search_vacancies(search_text=query, per_page=20)
            self.stdout.write(f"   Найдено: {len(vacancies)}")

            # Сохраняем в Firebase
            for vacancy in vacancies:
                data = {
                    'external_id': str(vacancy.get('id', '')),
                    'title': vacancy.get('name', ''),
                    'company': vacancy.get('employer', {}).get('name', ''),
                    'salary': vacancy.get('salary'),
                    'url': vacancy.get('alternate_url', ''),
                    'published_at': vacancy.get('published_at', ''),
                    'parsed_at': datetime.now().isoformat(),
                    'source': 'hh.ru'
                }

                # Сохраняем
                doc_id = f"hh_{vacancy['id']}"
                fb_manager.db.collection('vacancies').document(doc_id).set(data)

            time.sleep(1)  # Пауза между запросами

        self.stdout.write("✅ Синхронизация завершена!")