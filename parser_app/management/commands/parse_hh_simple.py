# parser_app/management/commands/parse_hh_simple.py
from django.core.management.base import BaseCommand
from parser_app.parsers.hh_parser import HHParserBS
from parser_app.models import Vacancy
import json
from datetime import datetime


class Command(BaseCommand):
    help = 'Простой парсинг вакансий с Firebase'

    def add_arguments(self, parser):
        parser.add_argument('--query', type=str, default='Python')
        parser.add_argument('--pages', type=int, default=1)
        parser.add_argument('--firebase', action='store_true', help='Сохранить в Firebase')
        parser.add_argument('--area', type=int, default=1, help='1-Москва, 2-СПб, 113-Россия')

    def handle(self, *args, **options):
        parser = HHParserBS()

        self.stdout.write(f"🚀 Парсинг: '{options['query']}'")
        self.stdout.write(f"📄 Страниц: {options['pages']}")
        self.stdout.write(f"📍 Регион: {self._get_area_name(options['area'])}")

        vacancies = parser.search_vacancies(
            query=options['query'],
            pages=options['pages'],
            area=options['area']
        )

        self.stdout.write(f"✅ Найдено вакансий: {len(vacancies)}")

        # Сохраняем в БД
        saved = 0
        for vacancy in vacancies:
            try:
                # Проверяем, существует ли уже по URL (более надежно)
                existing = Vacancy.objects.filter(url=vacancy['url']).first()

                if not existing:
                    Vacancy.objects.create(
                        title=vacancy['title'][:255],  # Ограничиваем длину
                        company=vacancy['company'][:255],
                        salary=vacancy.get('salary', ''),
                        city=vacancy.get('city', ''),
                        url=vacancy['url'],
                        source='hh',
                        created_at=datetime.now()
                    )
                    saved += 1
                    self.stdout.write(f"💾 [{saved}] {vacancy['title'][:50]}...")

            except Exception as e:
                self.stderr.write(f"❌ Ошибка сохранения: {e}")

        self.stdout.write(self.style.SUCCESS(f"\n🎉 Сохранено в БД: {saved} вакансий"))

        # Сохраняем в Firebase если нужно
        if options['firebase'] and saved > 0:
            self._save_to_firebase(vacancies)

    def _get_area_name(self, area_code):
        """Получить название региона по коду"""
        areas = {
            1: 'Москва',
            2: 'Санкт-Петербург',
            113: 'Россия'
        }
        return areas.get(area_code, f'Код {area_code}')

    def _save_to_firebase(self, vacancies):
        """Сохранение в Firebase"""
        try:
            from parser_app.firebase_manager import get_firebase_manager
            firebase = get_firebase_manager()

            saved_fb = 0
            for vacancy in vacancies:
                try:
                    # Подготавливаем данные
                    data = {
                        'title': vacancy['title'],
                        'company': vacancy['company'],
                        'salary': vacancy.get('salary', ''),
                        'city': vacancy.get('city', ''),
                        'url': vacancy['url'],
                        'source': 'hh',
                        'imported_at': datetime.now().isoformat(),
                        'created_at': datetime.now().isoformat(),
                    }

                    # Создаем ID документа
                    import re
                    match = re.search(r'vacancy/(\d+)', vacancy['url'])
                    if match:
                        doc_id = f"hh_{match.group(1)}"
                    else:
                        # Используем хэш если не нашли ID
                        doc_id = f"hh_{hash(vacancy['url']) % 1000000}"

                    # Сохраняем в Firebase
                    firebase.db.collection('vacancies').document(doc_id).set(data)
                    saved_fb += 1

                except Exception as e:
                    self.stderr.write(f"⚠️  Firebase ошибка вакансии: {e}")

            self.stdout.write(self.style.SUCCESS(f"🔥 Сохранено в Firebase: {saved_fb}"))

        except ImportError:
            self.stderr.write("❌ Модуль firebase_manager не найден")
        except Exception as e:
            self.stderr.write(f"❌ Ошибка Firebase: {e}")