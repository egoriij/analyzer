import requests
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import time
from django.utils.timezone import make_aware

logger = logging.getLogger(__name__)


class HHParser:
    """Парсер для HeadHunter API"""

    BASE_URL = "https://api.hh.ru"
    IT_VACANCIES_CATEGORY = "1.221"  # IT, разработка
    DEFAULT_PERIOD = 30  # дней для поиска

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'IT-Vacancy-Analyzer/1.0 (your-email@example.com)',
            'Accept': 'application/json'
        })

    def search_vacancies(self,
                         search_text: str = "",
                         period_days: int = None,
                         area: int = 1,  # Москва
                         per_page: int = 100) -> List[Dict]:
        """
        Поиск вакансий через HH API

        Args:
            search_text: Текст для поиска (Python, Java, etc.)
            period_days: За сколько дней искать
            area: ID региона (1 - Москва, 2 - СПб, 113 - Россия)
            per_page: Количество на странице (макс 100)

        Returns:
            List[Dict]: Список вакансий
        """
        period_days = period_days or self.DEFAULT_PERIOD
        date_from = datetime.now() - timedelta(days=period_days)

        params = {
            'text': f"NAME:({search_text})" if search_text else "",
            'specialization': self.IT_VACANCIES_CATEGORY,
            'area': area,
            'period': period_days,
            'per_page': per_page,
            'page': 0,
            'date_from': date_from.strftime('%Y-%m-%d'),
            'only_with_salary': True,  # Только с указанной зарплатой
            'search_field': 'name'  # Ищем в названии
        }

        all_vacancies = []

        try:
            while True:
                response = self.session.get(
                    f"{self.BASE_URL}/vacancies",
                    params=params,
                    timeout=30
                )
                response.raise_for_status()
                data = response.json()

                vacancies = data.get('items', [])
                all_vacancies.extend(vacancies)

                # Пагинация
                pages = data.get('pages', 0)
                params['page'] += 1

                if params['page'] >= pages or params['page'] >= 20:  # Ограничение API
                    break

                # Соблюдаем лимиты HH API
                time.sleep(0.5)

        except requests.exceptions.RequestException as e:
            logger.error(f"Ошибка при поиске вакансий: {e}")
            return []

        return all_vacancies

    def get_vacancy_details(self, vacancy_id: str) -> Optional[Dict]:
        """
        Получение детальной информации о вакансии

        Args:
            vacancy_id: ID вакансии на HH

        Returns:
            Dict: Детали вакансии
        """
        try:
            response = self.session.get(
                f"{self.BASE_URL}/vacancies/{vacancy_id}",
                timeout=10
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Ошибка при получении вакансии {vacancy_id}: {e}")
            return None

    def parse_vacancy(self, vacancy_data: Dict) -> Dict:
        """
        Преобразование данных HH API в нашу структуру

        Args:
            vacancy_data: Сырые данные из API

        Returns:
            Dict: Стандартизированные данные
        """
        # Обработка зарплаты
        salary_data = vacancy_data.get('salary')
        salary_from = salary_to = salary_currency = salary_gross = None

        if salary_data:
            salary_from = salary_data.get('from')
            salary_to = salary_data.get('to')
            salary_currency = salary_data.get('currency', 'RUR')
            salary_gross = salary_data.get('gross')

        # Обработка навыков
        key_skills = [skill.get('name', '') for skill in vacancy_data.get('key_skills', [])]

        # Обработка локации
        area = vacancy_data.get('area', {})
        city = area.get('name', '') if area else ''

        # Опыт работы
        experience = vacancy_data.get('experience', {}).get('name', '')

        # Тип занятости
        employment = vacancy_data.get('employment', {}).get('name', '')

        # Расписание
        schedule = vacancy_data.get('schedule', {}).get('name', '')

        return {
            'external_id': str(vacancy_data.get('id', '')),
            'title': vacancy_data.get('name', ''),
            'company': vacancy_data.get('employer', {}).get('name', ''),
            'salary_from': salary_from,
            'salary_to': salary_to,
            'salary_currency': salary_currency,
            'salary_gross': salary_gross,
            'city': city,
            'description': self._clean_description(vacancy_data.get('description', '')),
            'experience': experience,
            'employment_type': employment,
            'schedule': schedule,
            'key_skills': key_skills,
            'url': vacancy_data.get('alternate_url', ''),
            'published_at': make_aware(
                datetime.fromisoformat(vacancy_data.get('published_at', '').replace('Z', '+00:00'))
            ),
            'source': 'hh'
        }

    def _clean_description(self, description: str) -> str:
        """Очистка HTML из описания"""
        if not description:
            return ""

        # Простая очистка HTML тегов
        import re
        clean = re.compile('<.*?>')
        return re.sub(clean, '', description)

    def search_by_skills(self, skills: List[str], logic: str = "AND") -> List[Dict]:
        """
        Поиск вакансий по набору навыков

        Args:
            skills: Список навыков (Python, Django, etc.)
            logic: AND/OR логика поиска

        Returns:
            List[Dict]: Найденные вакансии
        """
        if not skills:
            return []

        # Формируем поисковый запрос
        if logic == "AND":
            search_text = " AND ".join(skills)
        else:
            search_text = " OR ".join(skills)

        return self.search_vacancies(search_text=search_text)