from django.core.management.base import BaseCommand
from parser_app.parsers.manager import ParserManager

class Command(BaseCommand):
    help = 'Парсинг вакансий с HH.ru'

    def add_arguments(self, parser):
        parser.add_argument(
            '--queries',
            type=str,
            help='Поисковые запросы через запятую',
            default='Python,Java,JavaScript'
        )
        parser.add_argument(
            '--limit',
            type=int,
            help='Лимит вакансий',
            default=200
        )
        parser.add_argument(
            '--update',
            action='store_true',
            help='Обновить существующие вакансии'
        )
        # Добавляем аргумент --firebase
        parser.add_argument(
            '--firebase',
            action='store_true',
            help='Сохранить данные в Firebase'
        )

    def handle(self, *args, **options):
        manager = ParserManager()

        # Если нужно обновить вакансии
        if options['update']:
            self.stdout.write("Обновление существующих вакансий...")
            stats = manager.update_existing_vacancies()
            self.stdout.write(self.style.SUCCESS(
                f"Обновлено: {stats['updated']}, Архивировано: {stats['archived']}"
            ))
        else:
            queries = [q.strip() for q in options['queries'].split(',')]
            self.stdout.write(f"Парсинг по запросам: {', '.join(queries)}")

            # Парсим вакансии
            stats = manager.parse_and_save_vacancies(
                search_queries=queries,
                limit=options['limit'],
                use_firebase=options['firebase']  # Передаем флаг для Firebase
            )

            self.stdout.write(self.style.SUCCESS(
                f"Парсинг завершен!\n"
                f"Найдено: {stats['total_found']}\n"
                f"Добавлено: {stats['new_added']}\n"
                f"Обновлено: {stats['updated']}\n"
                f"Ошибок: {stats['errors']}"
            ))

