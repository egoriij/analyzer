# parser_app/management/commands/parse_advanced.py
from django.core.management.base import BaseCommand
from parser_app.parsers.hh_parser_bs_nlp import HHParserBS
from firebase_admin import firestore
from datetime import datetime
import firebase_admin
from firebase_admin import credentials
import json


class Command(BaseCommand):
    help = 'Продвинутый парсинг вакансий с BeautifulSoup и NLP-анализом'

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

    def handle(self, *args, **options):
        parser = HHParserBS()
        self.stdout.write("🚀 Запуск продвинутого парсера с NLP-анализом...")
        self.stdout.write(f"🔍 Поиск: {options['query']}")
        self.stdout.write(f"📄 Страниц: {options['pages']}")

        # Инициализация Firestore
        firebase_client = None
        if options['firebase']:
            try:
                if not firebase_admin._apps:
                    cred = credentials.Certificate("firebase-credentials.json")
                    firebase_admin.initialize_app(cred)
                firebase_client = firestore.client()
                self.stdout.write("✅ Firebase подключен")
            except Exception as e:
                self.stderr.write(f"❌ Ошибка Firebase: {e}")
                return

        # Парсим вакансии
        vacancies = parser.search_vacancies(
            query=options['query'],
            pages=min(options['pages'], 5),  # Ограничение страниц
            area=1
        )

        self.stdout.write(f"\n✅ Найдено вакансий: {len(vacancies)}")

        saved_firebase = 0
        detailed_analysis = []

        # Сохраняем вакансии
        for i, vacancy in enumerate(vacancies, 1):
            try:
                self.stdout.write(f"\n{'=' * 50}")
                self.stdout.write(f"📋 Вакансия {i}/{len(vacancies)}")
                self.stdout.write(f"🏢 {vacancy['title']}")
                self.stdout.write(f"💼 {vacancy['company']}")
                self.stdout.write(f"💰 {vacancy['salary']}")
                self.stdout.write(f"📍 {vacancy['city']}")
                self.stdout.write(f"📊 Уровень: {vacancy['experience_level']}")

                # NLP-анализ
                if vacancy['skills']:
                    self.stdout.write(f"🛠️  Навыки: {', '.join(vacancy['skills'][:5])}")
                if vacancy['tech_stack']:
                    self.stdout.write(f"🧱 Стек: {', '.join(vacancy['tech_stack'])}")

                # Сохраняем в Firebase
                if firebase_client:
                    try:
                        vacancy_data = {
                            'title': vacancy['title'],
                            'company': vacancy['company'],
                            'salary': vacancy['salary'],
                            'city': vacancy['city'],
                            'experience': vacancy['experience'],
                            'url': vacancy['url'],
                            'description': vacancy['description'],
                            'skills': vacancy['skills'],
                            'experience_level': vacancy['experience_level'],
                            'tech_stack': vacancy['tech_stack'],
                            'source': 'hh.ru',
                            'parsed_at': vacancy['parsed_at'],
                            'published_at': datetime.now().isoformat(),
                            'nlp_analyzed': True
                        }

                        # Генерируем уникальный ID из заголовка
                        doc_id = f"hh_{hash(vacancy['title'] + vacancy['company'])}"
                        firebase_client.collection('vacancies').document(str(doc_id)).set(vacancy_data)
                        saved_firebase += 1
                        self.stdout.write("💾 Сохранено в Firebase")

                    except Exception as e:
                        self.stderr.write(f"❌ Ошибка сохранения в Firebase: {e}")

                # Собираем данные для анализа
                detailed_analysis.append({
                    'title': vacancy['title'],
                    'skills': vacancy['skills'],
                    'level': vacancy['experience_level'],
                    'stack': vacancy['tech_stack']
                })

            except Exception as e:
                self.stderr.write(f"❌ Ошибка обработки вакансии: {e}")

        # Выводим статистику
        self.stdout.write(f"\n{'=' * 50}")
        self.stdout.write("📊 СТАТИСТИКА ПАРСИНГА")
        self.stdout.write(f"{'=' * 50}")
        self.stdout.write(f"Всего вакансий: {len(vacancies)}")

        if saved_firebase:
            self.stdout.write(f"Сохранено в Firebase: {saved_firebase}")

        # Анализ рынка
        if detailed_analysis:
            all_skills = []
            levels = {}
            stacks = {}

            for item in detailed_analysis:
                all_skills.extend(item['skills'])
                levels[item['level']] = levels.get(item['level'], 0) + 1
                for stack in item['stack']:
                    stacks[stack] = stacks.get(stack, 0) + 1

            # Топ навыков
            from collections import Counter
            top_skills = Counter(all_skills).most_common(10)

            self.stdout.write(f"\n🔥 Топ-10 навыков:")
            for skill, count in top_skills:
                self.stdout.write(f"  {skill}: {count}")

            self.stdout.write(f"\n📈 Распределение по уровням:")
            for level, count in levels.items():
                self.stdout.write(f"  {level}: {count}")

            self.stdout.write(f"\n🧱 Технологические стеки:")
            for stack, count in stacks.items():
                self.stdout.write(f"  {stack}: {count}")

        # Экспорт в JSON
        if options['export']:
            try:
                with open(options['export'], 'w', encoding='utf-8') as f:
                    json.dump(vacancies, f, ensure_ascii=False, indent=2)
                self.stdout.write(f"\n💾 Экспорт в {options['export']} успешен")
            except Exception as e:
                self.stderr.write(f"❌ Ошибка экспорта: {e}")

        self.stdout.write(self.style.SUCCESS("\n🎉 Парсинг завершен!"))