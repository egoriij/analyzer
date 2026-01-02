from django.core.management.base import BaseCommand
from parser_app.parsers.hh_parser import HHParserBS
from firebase_admin import firestore
from datetime import datetime
import firebase_admin
from firebase_admin import credentials

class Command(BaseCommand):
    help = 'Простой парсинг вакансий'

    def add_arguments(self, parser):
        parser.add_argument('--query', type=str, default='Python', help="Поисковый запрос для вакансий")
        parser.add_argument('--pages', type=int, default=1, help="Количество страниц для парсинга")
        parser.add_argument('--firebase', action='store_true', help="Сохранить данные в Firebase")

    def handle(self, *args, **options):
        parser = HHParserBS()
        self.stdout.write("🚀 Запуск парсера BeautifulSoup...")

        # Инициализация Firestore
        if options['firebase']:
            if not firebase_admin._apps:
                cred = credentials.Certificate("D:/PythonProjects/analyzer/firebase-credentials.json")
                firebase_admin.initialize_app(cred)
            firebase_client = firestore.client()
        else:
            firebase_client = None

        # Парсим вакансии
        vacancies = parser.search_vacancies(
            query=options['query'],
            pages=options['pages'],
            area=1
        )

        self.stdout.write(f"✅ Найдено вакансий: {len(vacancies)}")

        saved = 0

        # Сохраняем вакансии в базе данных и/или Firebase
        for vacancy in vacancies:
            try:
                # Проверяем, существует ли уже вакансия в базе данных
                if firebase_client:
                    vacancy_data = {
                        'title': vacancy['title'],
                        'company': vacancy['company'],
                        'salary': vacancy.get('salary', ''),
                        'city': vacancy.get('city', ''),
                        'url': vacancy['url'],
                        'source': 'hh',
                        'published_at': datetime.now().isoformat()  # Преобразуем дату в строку
                    }
                    # Сохраняем в коллекцию "vacancies" Firebase
                    firebase_client.collection('vacancies').add(vacancy_data)
                    saved += 1
                    self.stdout.write(f"📲 Сохранено в Firebase: {vacancy['title'][:50]}...")
                else:
                    self.stdout.write(f"💾 Сохранено в БД: {vacancy['title'][:50]}...")

            except Exception as e:
                self.stderr.write(f"❌ Ошибка: {e}")

        self.stdout.write(self.style.SUCCESS(f"\n🎉 Сохранено в Firebase: {saved} вакансий"))
