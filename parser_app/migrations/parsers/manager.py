from django.db import transaction
from hh_parser import HHParser
from ..models import Vacancy
import logging

logger = logging.getLogger(__name__)


class ParserManager:
    """Управление процессом парсинга"""

    def __init__(self):
        self.hh_parser = HHParser()

    def parse_and_save_vacancies(self,
                                 search_queries: List[str] = None,
                                 limit: int = 200) -> Dict:
        """
        Основной метод парсинга и сохранения

        Args:
            search_queries: Список запросов для поиска
            limit: Максимальное количество вакансий

        Returns:
            Dict: Статистика парсинга
        """
        if search_queries is None:
            search_queries = [
                "Python", "Java", "JavaScript", "C++", "C#",
                "Data Science", "Machine Learning", "DevOps",
                "Backend разработчик", "Frontend разработчик"
            ]

        statistics = {
            'total_found': 0,
            'new_added': 0,
            'updated': 0,
            'errors': 0,
            'by_query': {}
        }

        try:
            for query in search_queries:
                logger.info(f"Поиск вакансий: {query}")

                # Поиск вакансий по запросу
                vacancies = self.hh_parser.search_vacancies(
                    search_text=query,
                    per_page=50
                )

                if not vacancies:
                    continue

                query_stats = self._process_vacancies(vacancies[:limit // len(search_queries)])
                statistics['total_found'] += len(vacancies)
                statistics['new_added'] += query_stats['new_added']
                statistics['updated'] += query_stats['updated']
                statistics['errors'] += query_stats['errors']
                statistics['by_query'][query] = query_stats

            return statistics

        except Exception as e:
            logger.error(f"Ошибка в парсинге: {e}")
            raise

    def _process_vacancies(self, vacancies_data: List[Dict]) -> Dict:
        """Обработка и сохранение вакансий"""
        stats = {'new_added': 0, 'updated': 0, 'errors': 0}

        with transaction.atomic():
            for vacancy_data in vacancies_data:
                try:
                    # Получаем детали вакансии
                    details = self.hh_parser.get_vacancy_details(vacancy_data['id'])
                    if not details:
                        stats['errors'] += 1
                        continue

                    # Парсим в нашу структуру
                    parsed_data = self.hh_parser.parse_vacancy(details)

                    # Проверяем существующую запись
                    existing = Vacancy.objects.filter(
                        external_id=parsed_data['external_id']
                    ).first()

                    if existing:
                        # Обновляем существующую
                        for key, value in parsed_data.items():
                            if hasattr(existing, key):
                                setattr(existing, key, value)
                        existing.save()
                        stats['updated'] += 1
                    else:
                        # Создаем новую
                        Vacancy.objects.create(**parsed_data)
                        stats['new_added'] += 1

                except Exception as e:
                    logger.error(f"Ошибка обработки вакансии: {e}")
                    stats['errors'] += 1

        return stats

    def update_existing_vacancies(self) -> Dict:
        """Обновление существующих вакансий (проверка актуальности)"""
        stats = {'checked': 0, 'archived': 0, 'updated': 0}

        # Получаем недавние вакансии
        recent_vacancies = Vacancy.objects.filter(
            source='hh',
            published_at__gte=datetime.now() - timedelta(days=60)
        )[:100]

        for vacancy in recent_vacancies:
            try:
                details = self.hh_parser.get_vacancy_details(vacancy.external_id)
                if not details:
                    # Вакансия удалена на HH
                    vacancy.is_parsed = False
                    vacancy.save()
                    stats['archived'] += 1
                else:
                    # Обновляем данные
                    parsed_data = self.hh_parser.parse_vacancy(details)
                    for key, value in parsed_data.items():
                        if hasattr(vacancy, key):
                            setattr(vacancy, key, value)
                    vacancy.save()
                    stats['updated'] += 1

                stats['checked'] += 1
                time.sleep(0.1)  # Не перегружаем API

            except Exception as e:
                logger.error(f"Ошибка обновления вакансии {vacancy.external_id}: {e}")

        return stats