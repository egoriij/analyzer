# parser_app/parsers/hh_parser_bs_nlp.py
import requests
from bs4 import BeautifulSoup
import re
from datetime import datetime
import time
import logging
from typing import List, Dict, Optional
import spacy
from nltk.tokenize import word_tokenize
from nltk.corpus import stopwords
import nltk

# Загрузка NLP-моделей
try:
    nlp = spacy.load("ru_core_news_sm")
except:
    spacy.cli.download("ru_core_news_sm")
    nlp = spacy.load("ru_core_news_sm")

# Загрузка стоп-слов
try:
    nltk.download('punkt', quiet=True)
    nltk.download('stopwords', quiet=True)
except:
    pass

logger = logging.getLogger(__name__)


class HHParserBS:
    """Парсер HH.ru с BeautifulSoup и NLP-анализом"""

    BASE_URL = "https://hh.ru"
    SEARCH_URL = "https://hh.ru/search/vacancy"

    def __init__(self, command=None):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
        })
        self.stop_words = set(stopwords.words('russian'))
        self.command = command  # Сохраняем ссылку на команду Django

    def log(self, message: str, style=None):
        """Логирование с поддержкой Django команд"""
        if self.command:
            if style == 'error':
                self.command.stderr.write(message)
            elif style == 'success':
                self.command.stdout.write(self.command.style.SUCCESS(message))
            else:
                self.command.stdout.write(message)
        else:
            print(message)

    def search_vacancies(self, query: str = "Python", pages: int = 1, area: int = 1) -> List[Dict]:
        """Поиск вакансий с парсингом HTML страниц"""
        vacancies = []

        self.log(f"🔍 Начинаем парсинг по запросу: '{query}'")

        for page in range(pages):
            try:
                params = {
                    'text': query,
                    'area': area,  # 1 - Москва, 2 - СПб
                    'page': page,
                    'items_on_page': 20,
                }

                self.log(f"📄 Парсим страницу {page + 1}/{pages}...")
                response = self.session.get(self.SEARCH_URL, params=params, timeout=30)
                response.raise_for_status()

                soup = BeautifulSoup(response.text, 'html.parser')

                # Ищем карточки вакансий
                # Попробуем несколько возможных селекторов
                vacancy_cards = []

                # Селектор 1 (новый)
                vacancy_cards = soup.find_all('div', class_='vacancy-serp-item-body')

                # Селектор 2 (старый)
                if not vacancy_cards:
                    vacancy_cards = soup.find_all('div', class_='vacancy-serp-item')

                # Селектор 3 (по data-qa атрибуту)
                if not vacancy_cards:
                    vacancy_cards = soup.find_all('div', {'data-qa': 'vacancy-serp__vacancy'})

                if not vacancy_cards:
                    self.log("⚠️  Не найдено карточек вакансий. Возможно изменилась структура сайта.", 'error')
                    # Сохраним HTML для отладки
                    with open(f'debug_page_{page}.html', 'w', encoding='utf-8') as f:
                        f.write(soup.prettify())
                    break

                self.log(f"   Найдено карточек: {len(vacancy_cards)}")

                for i, card in enumerate(vacancy_cards):
                    vacancy = self.parse_vacancy_card(card)
                    if vacancy:
                        vacancies.append(vacancy)
                        if len(vacancies) % 5 == 0:
                            self.log(f"   Обработано: {len(vacancies)} вакансий")

                time.sleep(1.5)  # Задержка между запросами

            except requests.exceptions.RequestException as e:
                self.log(f"❌ Ошибка сети при парсинге страницы {page}: {e}", 'error')
                continue
            except Exception as e:
                self.log(f"❌ Ошибка при парсинге страницы {page}: {e}", 'error')
                continue

        self.log(f"✅ Парсинг завершен. Найдено вакансий: {len(vacancies)}")
        return vacancies

    def parse_vacancy_card(self, card) -> Optional[Dict]:
        """Парсинг одной карточки вакансии"""
        try:
            # Извлечение названия и ссылки
            title_tag = card.find('a', class_='serp-item__title')
            if not title_tag:
                # Альтернативный поиск
                title_tag = card.find('a', {'data-qa': 'serp-item__title'})

            if not title_tag:
                return None

            title = title_tag.text.strip()
            url = title_tag.get('href', '').split('?')[0]

            # Извлечение компании
            company_tag = card.find('a', {'data-qa': 'vacancy-serp__vacancy-employer'})
            if not company_tag:
                company_tag = card.find('div', class_='vacancy-serp-item__meta-info-company')

            company = company_tag.text.strip() if company_tag else "Не указана"

            # Извлечение зарплаты
            salary_tag = card.find('span', {'data-qa': 'vacancy-serp__vacancy-compensation'})
            if not salary_tag:
                salary_tag = card.find('span', class_='bloko-header-section-3')

            salary = salary_tag.text.strip() if salary_tag else "Не указана"

            # Извлечение города
            location_tag = card.find('div', {'data-qa': 'vacancy-serp__vacancy-address'})
            if not location_tag:
                location_tag = card.find('span', {'data-qa': 'vacancy-serp__vacancy-address'})

            city = location_tag.text.strip().split(',')[0] if location_tag else "Не указан"

            # Извлечение опыта
            experience_tag = card.find('div', {'data-qa': 'vacancy-serp__vacancy-work-experience'})
            if not experience_tag:
                experience_tag = card.find('div', class_='vacancy-serp-item__meta-info')

            experience = experience_tag.text.strip() if experience_tag else "Не указан"

            # Парсинг детальной страницы для полного описания
            description = self.parse_vacancy_details(url)

            # NLP-анализ описания
            skills, experience_level, tech_stack = self.analyze_description(description)

            return {
                'title': title,
                'company': company,
                'salary': salary,
                'city': city,
                'experience': experience,
                'url': url,
                'description': description[:500] + '...' if len(description) > 500 else description,
                'skills': skills,
                'experience_level': experience_level,
                'tech_stack': tech_stack,
                'parsed_at': datetime.now().isoformat(),
                'source': 'hh.ru'
            }

        except Exception as e:
            logger.error(f"Ошибка парсинга карточки: {e}")
            return None

    def parse_vacancy_details(self, url: str) -> str:
        """Парсинг детальной страницы вакансии"""
        try:
            response = self.session.get(url, timeout=10)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'html.parser')

            # Поиск описания (может быть в разных тегах)
            description_div = soup.find('div', {'data-qa': 'vacancy-description'})
            if not description_div:
                description_div = soup.find('div', class_='vacancy-description')
            if not description_div:
                description_div = soup.find('div', class_='g-user-content')

            if description_div:
                # Очистка HTML тегов
                text = description_div.get_text(separator=' ', strip=True)
                # Удаление лишних пробелов
                text = ' '.join(text.split())
                return text
            else:
                return "Описание не найдено"

        except Exception as e:
            logger.error(f"Ошибка парсинга деталей {url}: {e}")
            return "Не удалось загрузить описание"

    def analyze_description(self, text: str) -> tuple:
        """NLP-анализ описания вакансии"""
        if not text or text in ["Не удалось загрузить описание", "Описание не найдено"]:
            return [], "Не определен", []

        # Анализ с помощью spaCy
        doc = nlp(text.lower())

        # Извлечение навыков (ключевые слова)
        skills = self.extract_skills(text)

        # Определение уровня опыта
        experience_level = self.detect_experience_level(text)

        # Определение технологического стека
        tech_stack = self.detect_tech_stack(text)

        return skills, experience_level, tech_stack

    def extract_skills(self, text: str) -> List[str]:
        """Извлечение ключевых навыков из текста"""
        # Расширенный словарь технологий и навыков
        tech_keywords = {
            'python': 'Python',
            'java': 'Java',
            'javascript': 'JavaScript',
            'js': 'JavaScript',
            'typescript': 'TypeScript',
            'react': 'React',
            'angular': 'Angular',
            'vue': 'Vue.js',
            'django': 'Django',
            'flask': 'Flask',
            'fastapi': 'FastAPI',
            'sql': 'SQL',
            'postgresql': 'PostgreSQL',
            'mysql': 'MySQL',
            'mongodb': 'MongoDB',
            'redis': 'Redis',
            'docker': 'Docker',
            'kubernetes': 'Kubernetes',
            'k8s': 'Kubernetes',
            'aws': 'AWS',
            'azure': 'Azure',
            'git': 'Git',
            'linux': 'Linux',
            'rest api': 'REST API',
            'rest': 'REST API',
            'graphql': 'GraphQL',
            'node.js': 'Node.js',
            'nodejs': 'Node.js',
            'express': 'Express.js',
            'spring': 'Spring',
            '.net': '.NET',
            'c#': 'C#',
            'c++': 'C++',
            'go': 'Go',
            'golang': 'Go',
            'php': 'PHP',
            'laravel': 'Laravel',
            'symfony': 'Symfony',
            'ruby': 'Ruby',
            'rails': 'Ruby on Rails',
            'scala': 'Scala',
            'kotlin': 'Kotlin',
            'swift': 'Swift',
        }

        found_skills = []
        text_lower = text.lower()

        for keyword, skill_name in tech_keywords.items():
            if keyword in text_lower:
                found_skills.append(skill_name)

        # Удаляем дубликаты и возвращаем
        unique_skills = list(set(found_skills))
        return sorted(unique_skills)[:15]  # Уникальные, максимум 15

    def detect_experience_level(self, text: str) -> str:
        """Определение уровня опыта"""
        text_lower = text.lower()

        level_keywords = {
            'Junior': ['junior', 'младш', 'начинающ', 'entry level', 'стажер', 'trainee'],
            'Middle': ['middle', 'средн', 'опыт', '3+ лет', '3+ года', '2+ года', 'от 2 лет'],
            'Senior': ['senior', 'старш', 'ведущ', '5+ лет', '5+ года', 'от 5 лет', 'lead', 'тимлид', 'руковод'],
            'Team Lead': ['team lead', 'тимлид', 'руковод', 'менеджер'],
        }

        for level, keywords in level_keywords.items():
            for keyword in keywords:
                if keyword in text_lower:
                    return level

        return 'Не определен'

    def detect_tech_stack(self, text: str) -> List[str]:
        """Определение технологического стека"""
        text_lower = text.lower()

        # Проверяем по ключевым словам
        if any(word in text_lower for word in ['frontend', 'front-end', 'верстальщик', 'верстк']):
            return ['Frontend']
        elif any(word in text_lower for word in ['backend', 'back-end', 'бэкенд']):
            return ['Backend']
        elif any(word in text_lower for word in ['fullstack', 'full stack', 'фуллстек']):
            return ['Fullstack']
        elif any(word in text_lower for word in ['devops', 'девопс']):
            return ['DevOps']
        elif any(word in text_lower for word in
                 ['data', 'аналитик', 'data science', 'ml', 'ai', 'искусственный интеллект']):
            return ['Data Science']
        elif any(word in text_lower for word in ['mobile', 'мобильн', 'android', 'ios']):
            return ['Mobile']
        else:
            return ['Other']