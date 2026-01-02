# parser_app/parsers/bs_utils.py
from bs4 import BeautifulSoup
import re
from urllib.parse import urljoin


class BSUtils:
    """Утилиты для работы с BeautifulSoup"""

    @staticmethod
    def extract_text(element, default=''):
        """Извлечение текста из элемента"""
        if element:
            text = element.get_text(strip=True)
            # Очищаем от лишних пробелов
            return re.sub(r'\s+', ' ', text)
        return default

    @staticmethod
    def extract_attribute(element, attr, default=''):
        """Извлечение атрибута из элемента"""
        if element and element.has_attr(attr):
            return element[attr]
        return default

    @staticmethod
    def find_by_data_qa(soup, data_qa_value, element_type='div'):
        """Поиск элемента по data-qa атрибуту"""
        return soup.find(element_type, {'data-qa': data_qa_value})

    @staticmethod
    def find_all_by_data_qa(soup, data_qa_value, element_type='div'):
        """Поиск всех элементов по data-qa"""
        return soup.find_all(element_type, {'data-qa': data_qa_value})

    @staticmethod
    def clean_html_text(html_text):
        """Очистка HTML текста"""
        if not html_text:
            return ''

        soup = BeautifulSoup(html_text, 'html.parser')

        # Удаляем скрипты и стили
        for script in soup(["script", "style"]):
            script.decompose()

        # Получаем текст
        text = soup.get_text()

        # Очищаем от лишних пробелов и переносов
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        text = ' '.join(chunk for chunk in chunks if chunk)

        return text

    @staticmethod
    def parse_salary_text(salary_text):
        """Парсинг текста зарплаты"""
        if not salary_text:
            return {'from': None, 'to': None, 'currency': None, 'text': ''}

        # Паттерны для зарплат
        patterns = [
            r'от\s+(\d+[\d\s]*)\s*(\D+)',  # от 100 000 руб
            r'до\s+(\d+[\d\s]*)\s*(\D+)',  # до 200 000 руб
            r'(\d+[\d\s]*)\s*[-–]\s*(\d+[\d\s]*)\s*(\D+)',  # 100 000 - 200 000 руб
        ]

        for pattern in patterns:
            match = re.search(pattern, salary_text, re.IGNORECASE)
            if match:
                groups = match.groups()
                if len(groups) == 2:  # от/до
                    if 'от' in salary_text.lower():
                        return {'from': int(groups[0].replace(' ', '')),
                                'to': None,
                                'currency': groups[1].strip(),
                                'text': salary_text}
                    else:  # до
                        return {'from': None,
                                'to': int(groups[0].replace(' ', '')),
                                'currency': groups[1].strip(),
                                'text': salary_text}
                elif len(groups) == 3:  # диапазон
                    return {'from': int(groups[0].replace(' ', '')),
                            'to': int(groups[1].replace(' ', '')),
                            'currency': groups[2].strip(),
                            'text': salary_text}

        return {'from': None, 'to': None, 'currency': None, 'text': salary_text}