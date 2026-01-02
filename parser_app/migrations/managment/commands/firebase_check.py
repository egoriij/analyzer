# parser_app/management/commands/firebase_check.py
from django.core.management.base import BaseCommand
from parser_app.firebase_manager import get_firebase_manager
import json


class Command(BaseCommand):
    help = 'Проверка и управление Firebase'

    def add_arguments(self, parser):
        parser.add_argument('--list', action='store_true', help='Список вакансий')
        parser.add_argument('--count', action='store_true', help='Количество документов')
        parser.add_argument('--export', type=str, help='Экспорт в JSON файл')
        parser.add_argument('--test', action='store_true', help='Тест подключения')

    def handle(self, *args, **options):
        manager = get_firebase_manager()

        if not manager.is_connected():
            self.stdout.write(self.style.ERROR("❌ Firebase не подключен!"))
            return

        self.stdout.write(self.style.SUCCESS("✅ Firebase подключен"))

        if options['test']:
            # Тестовая запись
            test_data = {
                'test': True,
                'message': 'Тест из Django',
                'timestamp': '2024-01-01T00:00:00'
            }

            doc_id = manager.save_vacancy(test_data)
            if doc_id:
                self.stdout.write(self.style.SUCCESS(f"✅ Тестовая запись создана: {doc_id}"))

        if options['list']:
            vacancies = manager.get_vacancies(limit=10)

            self.stdout.write(f"\n📋 Последние {len(vacancies)} вакансий:")
            for i, vacancy in enumerate(vacancies, 1):
                title = vacancy.get('title', 'Без названия')[:40]
                company = vacancy.get('company', 'Не указано')
                self.stdout.write(f"{i}. {title} - {company}")

        if options['count']:
            vacancies = manager.get_vacancies(limit=1000)
            self.stdout.write(f"📊 Всего вакансий в Firebase: {len(vacancies)}")

        if options['export']:
            vacancies = manager.get_vacancies(limit=100)

            export_data = []
            for vacancy in vacancies:
                export_data.append({
                    'id': vacancy.get('firebase_id'),
                    'title': vacancy.get('title'),
                    'company': vacancy.get('company'),
                    'city': vacancy.get('city'),
                    'skills': vacancy.get('key_skills', []),
                    'url': vacancy.get('url')
                })

            with open(options['export'], 'w', encoding='utf-8') as f:
                json.dump(export_data, f, indent=2, ensure_ascii=False)

            self.stdout.write(self.style.SUCCESS(f"✅ Экспортировано {len(export_data)} вакансий в {options['export']}"))