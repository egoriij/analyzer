# parser_app/management/commands/firebase_sync.py
from django.core.management.base import BaseCommand
from parser_app.models import Vacancy
from datetime import datetime


class Command(BaseCommand):
    help = 'Синхронизация всех вакансий с Firebase'

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=100, help='Лимит вакансий')
        parser.add_argument('--force', action='store_true', help='Перезаписать существующие')

    def handle(self, *args, **options):
        try:
            from parser_app.firebase_manager import get_firebase_manager
            firebase = get_firebase_manager()

            # Получаем вакансии
            vacancies = Vacancy.objects.all()[:options['limit']]

            self.stdout.write(f"📊 Вакансий для синхронизации: {vacancies.count()}")

            if vacancies.count() == 0:
                self.stdout.write("❌ Нет данных для синхронизации")
                return

            saved = 0
            updated = 0

            for i, vacancy in enumerate(vacancies):
                try:
                    # Подготавливаем данные
                    data = {
                        'title': vacancy.title,
                        'company': vacancy.company,
                        'salary': vacancy.salary or '',
                        'city': vacancy.city or '',
                        'url': vacancy.url,
                        'source': 'hh',
                        'created_at': vacancy.created_at.isoformat() if vacancy.created_at else datetime.now().isoformat(),
                        'imported_at': datetime.now().isoformat(),
                    }

                    # Создаем ID
                    import re
                    match = re.search(r'vacancy/(\d+)', vacancy.url)
                    if match:
                        doc_id = f"hh_{match.group(1)}"
                    else:
                        doc_id = f"hh_{vacancy.id}"

                    # Проверяем существует ли документ
                    existing = firebase.db.collection('vacancies').document(doc_id).get()

                    if existing.exists and not options['force']:
                        # Обновляем существующий
                        firebase.db.collection('vacancies').document(doc_id).update(data)
                        updated += 1
                    else:
                        # Создаем новый
                        firebase.db.collection('vacancies').document(doc_id).set(data)
                        saved += 1

                    if (i + 1) % 10 == 0:
                        self.stdout.write(f"📤 Обработано: {i + 1}/{vacancies.count()}")

                except Exception as e:
                    self.stderr.write(f"⚠️  Ошибка вакансии {vacancy.id}: {e}")

            self.stdout.write(self.style.SUCCESS(f"\n🎯 Результат синхронизации:"))
            self.stdout.write(f"   ✅ Сохранено новых: {saved}")
            self.stdout.write(f"   🔄 Обновлено: {updated}")
            self.stdout.write(f"   📊 Всего в Firebase: {saved + updated}")

        except ImportError as e:
            self.stderr.write(f"❌ Ошибка импорта Firebase: {e}")
        except Exception as e:
            self.stderr.write(f"❌ Ошибка синхронизации: {e}")