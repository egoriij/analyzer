# parser_app/parsers/hh_parser.py - исправленная версия
import requests
from bs4 import BeautifulSoup
import logging
import time
import re
from datetime import datetime
from urllib.parse import urljoin, quote_plus

logger = logging.getLogger(__name__)


class HHParserBS:
    """Парсер HeadHunter с BeautifulSoup"""

    BASE_URL = "https://hh.ru"

    def __init__(self, use_cache=True):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7',
        })

    def search_vacancies(self, query="Python", pages=3, area=1):
        """Поиск вакансий через парсинг HTML"""

        all_vacancies = []

        for page in range(pages):
            print(f"📄 Страница {page + 1}/{pages}")  # ИСПРАВЛЕНО: было self.stdout.write

            # Формируем URL для поиска
            url = self._build_search_url(query, area, page)

            try:
                response = self.session.get(url, timeout=30)
                response.raise_for_status()

                soup = BeautifulSoup(response.text, 'html.parser')

                # Парсим вакансии (структура HH может меняться)
                vacancies = self._parse_vacancies_from_soup(soup)

                all_vacancies.extend(vacancies)

                print(f"✅ Найдено на странице: {len(vacancies)}")  # ИСПРАВЛЕНО

                # Пауза между запросами
                time.sleep(1)

            except Exception as e:
                print(f"❌ Ошибка на странице {page}: {e}")  # ИСПРАВЛЕНО
                break

        return all_vacancies

    def _build_search_url(self, query, area, page):
        """Построение URL для поиска"""
        # Кодируем запрос
        encoded_query = quote_plus(query)

        # URL для поиска (пример - может меняться)
        if area == 1:  # Москва
            area_param = "1"
        elif area == 2:  # СПб
            area_param = "2"
        else:  # Россия
            area_param = "113"

        url = f"{self.BASE_URL}/search/vacancy"
        params = {
            'text': encoded_query,
            'area': area_param,
            'page': page,
            'items_on_page': 20,
        }

        # Собираем URL с параметрами
        from urllib.parse import urlencode
        return f"{url}?{urlencode(params)}"

    def _parse_vacancies_from_soup(self, soup):
        """Парсинг вакансий из HTML"""
        vacancies = []

        # Ищем контейнеры с вакансиями
        # Пробуем разные селекторы
        vacancy_blocks = []

        # Селектор 1: по data-qa атрибуту
        vacancy_blocks = soup.find_all('div', {'data-qa': 'vacancy-serp__vacancy'})

        # Селектор 2: по классу
        if not vacancy_blocks:
            vacancy_blocks = soup.find_all('div', class_='vacancy-serp-item')

        # Селектор 3: другой класс
        if not vacancy_blocks:
            vacancy_blocks = soup.find_all('div', class_='serp-item')

        # Селектор 4: по тегу article
        if not vacancy_blocks:
            vacancy_blocks = soup.find_all('article')

        print(f"🧩 Найдено блоков вакансий: {len(vacancy_blocks)}")  # ИСПРАВЛЕНО

        for block in vacancy_blocks:
            try:
                vacancy = self._parse_single_vacancy(block)
                if vacancy:
                    vacancies.append(vacancy)
            except Exception as e:
                print(f"⚠️  Ошибка парсинга вакансии: {e}")  # ИСПРАВЛЕНО
                continue

        return vacancies

    def _parse_single_vacancy(self, block):
        """Парсинг одной вакансии"""
        # Название вакансии
        title_elem = None

        # Пробуем разные селекторы для заголовка
        selectors = [
            ('a', {'data-qa': 'serp-item__title'}),
            ('a', {'class': 'serp-item__title'}),
            ('a', {'class': 'bloko-link'}),
            ('h3', {}),
            ('a', {}),
        ]

        for tag_name, attrs in selectors:
            if attrs:
                title_elem = block.find(tag_name, attrs)
            else:
                title_elem = block.find(tag_name)

            if title_elem and title_elem.text.strip():
                break

        if not title_elem or not title_elem.text.strip():
            return None

        title = title_elem.text.strip()
        url = title_elem.get('href', '')

        # Полный URL
        if url and not url.startswith('http'):
            url = urljoin(self.BASE_URL, url)

        # Компания
        company_elem = block.find('a', {'data-qa': 'vacancy-serp__vacancy-employer'})
        if not company_elem:
            company_elem = block.find('div', class_='vacancy-serp-item__meta-info-company')
        if not company_elem:
            company_elem = block.find('span', class_='company-name')

        company = company_elem.text.strip() if company_elem else 'Не указано'

        # Зарплата
        salary_elem = block.find('span', {'data-qa': 'vacancy-serp__vacancy-compensation'})
        if not salary_elem:
            salary_elem = block.find('div', class_='vacancy-serp-item__compensation')
        if not salary_elem:
            salary_elem = block.find('span', class_='bloko-header-section-2')

        salary = salary_elem.text.strip() if salary_elem else ''

        # Город
        city_elem = block.find('div', {'data-qa': 'vacancy-serp__vacancy-address'})
        if not city_elem:
            city_elem = block.find('div', class_='vacancy-serp-item__meta-info')
        if not city_elem:
            city_elem = block.find('span', class_='bloko-text')

        city = city_elem.text.strip() if city_elem else ''

        # Опыт работы
        experience_elem = block.find('div', {'data-qa': 'vacancy-serp__vacancy-work-experience'})
        experience = experience_elem.text.strip() if experience_elem else ''

        # Получаем ID вакансии из URL
        vacancy_id = self._extract_vacancy_id(url)

        return {
            'id': vacancy_id,
            'title': title,
            'company': company,
            'salary': salary,
            'city': city,
            'experience': experience,
            'url': url,
            'source': 'hh'
        }

    def _extract_vacancy_id(self, url):
        """Извлечение ID вакансии из URL"""
        match = re.search(r'vacancy/(\d+)', url)
        return match.group(1) if match else ''

    def get_vacancy_details(self, vacancy_url):
        """Получение детальной информации о вакансии"""
        try:
            response = self.session.get(vacancy_url, timeout=30)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'html.parser')

            # Описание вакансии
            description_elem = soup.find('div', {'data-qa': 'vacancy-description'})
            if not description_elem:
                description_elem = soup.find('div', class_='vacancy-description')
            if not description_elem:
                description_elem = soup.find('div', class_='g-user-content')

            description = description_elem.text.strip() if description_elem else ''

            # Навыки
            skills_elem = soup.find('div', {'data-qa': 'skills-element'})
            if not skills_elem:
                skills_elem = soup.find('div', class_='bloko-tag-list')

            skills = []
            if skills_elem:
                skill_tags = skills_elem.find_all('span', class_='bloko-tag__section')
                skills = [tag.text.strip() for tag in skill_tags]

            return {
                'description': description,
                'skills': skills,
            }

        except Exception as e:
            print(f"❌ Ошибка получения деталей вакансии: {e}")
            return {'description': '', 'skills': []}

    def get_hh_parser(parser_type='bs'):
        """Фабрика для получения парсера (необходима для firebase_sync)"""
        return HHParserBS()

    # Также добавьте метод для проверки селекторов
    def test_selectors():
        """Тест селекторов"""
        parser = HHParserBS()

        print("🧪 Тестируем селекторы...")

        # Тестовый запрос
        vacancies = parser.search_vacancies(
            query="Python",
            pages=1,
            area=1
        )

        print(f"\n🎯 Найдено вакансий: {len(vacancies)}")

        if vacancies:
            print("\n📋 Пример вакансии:")
            print(f"   Название: {vacancies[0]['title']}")
            print(f"   Компания: {vacancies[0]['company']}")
            print(f"   Зарплата: {vacancies[0]['salary']}")
            print(f"   Город: {vacancies[0]['city']}")
            print(f"   URL: {vacancies[0]['url']}")

        return len(vacancies)

    if __name__ == "__main__":
        test_selectors()