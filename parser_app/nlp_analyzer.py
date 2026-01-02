# parser_app/nlp_analyzer.py
import re
from typing import Dict, List, Tuple, Any
from collections import Counter
import json
from datetime import datetime

# Импорты с обработкой ошибок
try:
    import nltk

    NLTK_AVAILABLE = True
    # Скачиваем необходимые данные NLTK при первом запуске
    try:
        nltk.data.find('tokenizers/punkt')
    except LookupError:
        nltk.download('punkt')
        nltk.download('punkt_tab')

    try:
        nltk.data.find('corpora/stopwords')
    except LookupError:
        nltk.download('stopwords')

except ImportError:
    NLTK_AVAILABLE = False
    print("⚠️  NLTK не установлен. Установите: pip install nltk")

try:
    import spacy

    SPACY_AVAILABLE = True
    # Пробуем загрузить русскую модель
    try:
        nlp = spacy.load("ru_core_news_sm")
        SPACY_MODEL_LOADED = True
    except:
        # Пробуем английскую как fallback
        try:
            nlp = spacy.load("en_core_web_sm")
            SPACY_MODEL_LOADED = True
            print("⚠️  Русская модель SpaCy не найдена, используем английскую")
        except:
            SPACY_MODEL_LOADED = False
            print("⚠️  Модель SpaCy не загружена. Загрузите: python -m spacy download ru_core_news_sm")
except ImportError:
    SPACY_AVAILABLE = False
    SPACY_MODEL_LOADED = False
    print("⚠️  SpaCy не установлен. Установите: pip install spacy")

from .redis_cache import SimpleRedisCache


class NLPAnalyzer:
    """Анализатор текстов вакансий с использованием NLP"""

    def __init__(self, use_cache: bool = True):
        self.cache = SimpleRedisCache(db=1) if use_cache else None

        # Технологии для анализа (расширенный список)
        self.tech_keywords = {
            'python': ['python', 'django', 'flask', 'fastapi', 'pandas', 'numpy', 'scikit-learn'],
            'javascript': ['javascript', 'typescript', 'react', 'vue', 'angular', 'node.js', 'express'],
            'java': ['java', 'spring', 'kotlin', 'scala', 'hibernate'],
            'csharp': ['c#', '.net', 'asp.net', 'entity framework'],
            'php': ['php', 'laravel', 'symfony', 'wordpress'],
            'devops': ['docker', 'kubernetes', 'aws', 'azure', 'gcp', 'ci/cd', 'jenkins', 'gitlab'],
            'databases': ['sql', 'postgresql', 'mysql', 'mongodb', 'redis', 'elasticsearch'],
            'mobile': ['android', 'ios', 'swift', 'kotlin', 'react native', 'flutter'],
            'ml_ai': ['machine learning', 'ml', 'ai', 'data science', 'tensorflow', 'pytorch', 'neural networks'],
            'tools': ['git', 'linux', 'bash', 'nginx', 'apache', 'jira', 'confluence']
        }

        # Русские стоп-слова
        self.russian_stopwords = set([
            'и', 'в', 'во', 'не', 'что', 'он', 'на', 'я', 'с', 'со', 'как', 'а', 'то', 'все',
            'она', 'так', 'его', 'но', 'да', 'ты', 'к', 'у', 'же', 'вы', 'за', 'бы', 'по',
            'только', 'ее', 'мне', 'было', 'вот', 'от', 'меня', 'еще', 'нет', 'о', 'из', 'ему',
            'теперь', 'когда', 'даже', 'ну', 'вдруг', 'ли', 'если', 'уже', 'или', 'ни', 'быть',
            'был', 'него', 'до', 'вас', 'нибудь', 'опять', 'уж', 'вам', 'ведь', 'там', 'потом',
            'себя', 'ничего', 'ей', 'может', 'они', 'тут', 'где', 'есть', 'надо', 'ней', 'для',
            'мы', 'тебя', 'их', 'чем', 'была', 'сам', 'чтоб', 'без', 'будто', 'чего', 'раз',
            'тоже', 'себе', 'под', 'будет', 'ж', 'тогда', 'кто', 'этот', 'того', 'потому',
            'этого', 'какой', 'совсем', 'ним', 'здесь', 'этом', 'один', 'почти', 'мой', 'тем',
            'чтобы', 'нее', 'сейчас', 'были', 'куда', 'зачем', 'всех', 'никогда', 'можно',
            'при', 'наконец', 'два', 'об', 'другой', 'хоть', 'после', 'над', 'больше', 'тот',
            'через', 'эти', 'нас', 'про', 'всего', 'них', 'какая', 'много', 'разве', 'три',
            'эту', 'моя', 'впрочем', 'хорошо', 'свою', 'этой', 'перед', 'иногда', 'лучше',
            'чуть', 'том', 'нельзя', 'такой', 'им', 'более', 'всегда', 'конечно', 'всю', 'между'
        ])

    def analyze_vacancy_text(self, text: str, use_cache: bool = True) -> Dict[str, Any]:
        """
        Анализ текста вакансии с использованием NLP

        Args:
            text: Текст описания вакансии
            use_cache: Использовать кеш

        Returns:
            Dict: Результаты анализа
        """
        if not text:
            return {
                'technologies': {},
                'keywords': [],
                'experience_level': 'unknown',
                'salary_indicator': False,
                'word_count': 0
            }

        # Кеширование по хешу текста
        if use_cache and self.cache:
            text_hash = str(hash(text))
            cache_key = f"nlp_analysis:{text_hash}"

            cached_result = self.cache.get(cache_key)
            if cached_result:
                return cached_result

        # Основной анализ
        results = {
            'technologies': self._extract_technologies(text),
            'keywords': self._extract_keywords(text),
            'experience_level': self._detect_experience_level(text),
            'salary_indicator': self._has_salary_info(text),
            'word_count': len(text.split()),
            'readability_score': self._calculate_readability(text),
            'sentiment': self._analyze_sentiment(text),
            'analyzed_at': datetime.now().isoformat()
        }

        # Дополнительный анализ с SpaCy если доступно
        if SPACY_MODEL_LOADED:
            spacy_results = self._spacy_analysis(text)
            results.update(spacy_results)

        # Дополнительный анализ с NLTK если доступно
        if NLTK_AVAILABLE:
            nltk_results = self._nltk_analysis(text)
            results.update(nltk_results)

        # Сохраняем в кеш
        if use_cache and self.cache:
            self.cache.set(cache_key, results, expire=86400)  # 24 часа

        return results

    def _extract_technologies(self, text: str) -> Dict[str, int]:
        """Извлечение технологий из текста"""
        text_lower = text.lower()
        technologies = {}

        for category, keywords in self.tech_keywords.items():
            count = 0
            for keyword in keywords:
                # Ищем как отдельное слово
                pattern = r'\b' + re.escape(keyword) + r'\b'
                matches = len(re.findall(pattern, text_lower, re.IGNORECASE))
                count += matches

            if count > 0:
                technologies[category] = count

        return technologies

    def _extract_keywords(self, text: str, top_n: int = 20) -> List[Tuple[str, int]]:
        """Извлечение ключевых слов из текста"""
        # Очистка текста
        text = text.lower()
        text = re.sub(r'[^\w\s]', ' ', text)  # Удаляем пунктуацию
        text = re.sub(r'\d+', ' ', text)  # Удаляем числа

        # Токенизация
        words = text.split()

        # Удаляем стоп-слова
        words = [word for word in words if word not in self.russian_stopwords and len(word) > 2]

        # Подсчитываем частоту
        word_freq = Counter(words)

        # Возвращаем топ-N ключевых слов
        return word_freq.most_common(top_n)

    def _detect_experience_level(self, text: str) -> str:
        """Определение уровня опыта (junior/middle/senior)"""
        text_lower = text.lower()

        # Паттерны для каждого уровня
        junior_patterns = [
            r'junior', r'начинающий', r'стажер', r'intern', r'без опыта',
            r'от 0 до 1 года', r'0-1 год', r'entry level'
        ]

        middle_patterns = [
            r'middle', r'средний', r'опыт от 1 года', r'1-3 года', r'2-5 лет',
            r'от 2 лет', r'intermediate'
        ]

        senior_patterns = [
            r'senior', r'старший', r'ведущий', r'team lead', r'architect',
            r'опыт от 3 лет', r'3\+ лет', r'5\+ лет', r'senior level'
        ]

        # Проверяем паттерны
        senior_score = sum(len(re.findall(pattern, text_lower)) for pattern in senior_patterns)
        middle_score = sum(len(re.findall(pattern, text_lower)) for pattern in middle_patterns)
        junior_score = sum(len(re.findall(pattern, text_lower)) for pattern in junior_patterns)

        # Определяем уровень
        if senior_score > 0:
            return 'senior'
        elif middle_score > 0:
            return 'middle'
        elif junior_score > 0:
            return 'junior'
        else:
            # Пытаемся определить по контексту
            if re.search(r'опыт\s+работы', text_lower):
                return 'middle'  # По умолчанию middle если упоминается опыт работы
            return 'unknown'

    def _has_salary_info(self, text: str) -> bool:
        """Проверка наличия информации о зарплате"""
        patterns = [
            r'\$\d+', r'\d+\$', r'\d+\s*руб', r'\d+\s*₽', r'\d+\s*р\.',
            r'от\s*\d+', r'до\s*\d+', r'зп\s*\d+', r'зарплата\s*\d+',
            r'оклад\s*\d+', r'compensation', r'salary'
        ]

        text_lower = text.lower()
        for pattern in patterns:
            if re.search(pattern, text_lower):
                return True

        return False

    def _calculate_readability(self, text: str) -> float:
        """Рассчет показателя читаемости текста"""
        if not text:
            return 0.0

        # Простой показатель читаемости на основе средней длины предложений
        sentences = re.split(r'[.!?]+', text)
        sentences = [s.strip() for s in sentences if s.strip()]

        if not sentences:
            return 0.0

        words = text.split()
        avg_sentence_length = len(words) / len(sentences) if sentences else 0

        # Нормализуем показатель (чем короче предложения - тем лучше читаемость)
        readability = max(0, 100 - avg_sentence_length)
        return min(100, readability) / 100  # Нормализуем к 0-1

    def _analyze_sentiment(self, text: str) -> str:
        """Простой анализ тональности текста"""
        positive_words = [
            'преимущество', 'требование', 'обязанность', 'успех', 'развитие',
            'перспектива', 'интересный', 'современный', 'динамичный', 'стабильный',
            'комфортный', 'дружный', 'профессиональный', 'карьерный', 'рост'
        ]

        negative_words = [
            'обязан', 'требуется', 'необходим', 'должен', 'строго',
            'обязательно', 'исключительно', 'только', 'жесткий', 'срочно',
            'сверх', 'переработка', 'ночные', 'выходные'
        ]

        text_lower = text.lower()
        positive_count = sum(text_lower.count(word) for word in positive_words)
        negative_count = sum(text_lower.count(word) for word in negative_words)

        if positive_count > negative_count * 1.5:
            return 'positive'
        elif negative_count > positive_count * 1.5:
            return 'negative'
        else:
            return 'neutral'

    def _spacy_analysis(self, text: str) -> Dict[str, Any]:
        """Анализ с использованием SpaCy"""
        if not SPACY_MODEL_LOADED or not text:
            return {}

        try:
            doc = nlp(text[:10000])  # Ограничиваем длину для производительности

            # Извлекаем именованные сущности
            entities = {}
            for ent in doc.ents:
                if ent.label_ not in entities:
                    entities[ent.label_] = []
                entities[ent.label_].append(ent.text)

            # Извлекаем существительные (часто это навыки/технологии)
            nouns = [token.text for token in doc if token.pos_ == 'NOUN' and len(token.text) > 3]

            # Анализ зависимостей для понимания требований
            requirements = []
            for token in doc:
                if token.dep_ == 'nsubj' and 'треб' in token.text.lower():
                    requirements.append(token.text)

            return {
                'entities': entities,
                'top_nouns': Counter(nouns).most_common(10),
                'sentence_count': len(list(doc.sents)),
                'avg_token_length': sum(len(token.text) for token in doc) / len(doc) if doc else 0
            }

        except Exception as e:
            print(f"⚠️  Ошибка SpaCy анализа: {e}")
            return {}

    def _nltk_analysis(self, text: str) -> Dict[str, Any]:
        """Анализ с использованием NLTK"""
        if not NLTK_AVAILABLE or not text:
            return {}

        try:
            # Токенизация предложений
            sentences = nltk.sent_tokenize(text, language='russian')

            # Токенизация слов
            words = nltk.word_tokenize(text.lower(), language='russian')

            # Частеречная разметка (POS tagging)
            pos_tags = nltk.pos_tag(words, lang='rus')

            # Извлекаем прилагательные (для понимания требований)
            adjectives = [word for word, pos in pos_tags if pos.startswith('A')]

            return {
                'sentence_count': len(sentences),
                'unique_words': len(set(words)),
                'lexical_diversity': len(set(words)) / len(words) if words else 0,
                'top_adjectives': Counter(adjectives).most_common(10)
            }

        except Exception as e:
            print(f"⚠️  Ошибка NLTK анализа: {e}")
            return {}

    def analyze_vacancy_batch(self, vacancies_data: List[Dict], use_cache: bool = True) -> Dict[str, Any]:
        """
        Анализ пакета вакансий

        Args:
            vacancies_data: Список словарей с данными вакансий
            use_cache: Использовать кеш

        Returns:
            Dict: Агрегированные результаты анализа
        """
        cache_key = f"batch_analysis:{hash(str(vacancies_data))}" if vacancies_data else "batch_analysis:empty"

        if use_cache and self.cache:
            cached_result = self.cache.get(cache_key)
            if cached_result:
                return cached_result

        all_technologies = Counter()
        all_keywords = Counter()
        experience_levels = Counter()
        sentiment_counts = Counter()
        total_vacancies = len(vacancies_data)

        for vacancy in vacancies_data:
            text = vacancy.get('description', '') + ' ' + vacancy.get('title', '')
            analysis = self.analyze_vacancy_text(text, use_cache=False)  # Не кешируем внутри

            # Агрегируем технологии
            for tech, count in analysis.get('technologies', {}).items():
                all_technologies[tech] += count

            # Агрегируем ключевые слова
            for keyword, count in analysis.get('keywords', []):
                all_keywords[keyword] += count

            # Считаем уровни опыта
            experience_levels[analysis.get('experience_level', 'unknown')] += 1

            # Считаем тональность
            sentiment_counts[analysis.get('sentiment', 'neutral')] += 1

        results = {
            'total_vacancies_analyzed': total_vacancies,
            'top_technologies': all_technologies.most_common(10),
            'top_keywords': all_keywords.most_common(20),
            'experience_distribution': dict(experience_levels),
            'sentiment_distribution': dict(sentiment_counts),
            'avg_word_count': sum(analysis.get('word_count', 0) for analysis in
                                  [self.analyze_vacancy_text(v.get('description', '')) for v in
                                   vacancies_data]) / total_vacancies if total_vacancies > 0 else 0,
            'salary_indicator_rate': sum(1 for v in vacancies_data if self._has_salary_info(
                v.get('description', ''))) / total_vacancies if total_vacancies > 0 else 0,
            'analyzed_at': datetime.now().isoformat()
        }

        # Сохраняем в кеш
        if use_cache and self.cache:
            self.cache.set(cache_key, results, expire=3600)  # 1 час

        return results

    def extract_skills_for_vacancy(self, vacancy_data: Dict) -> List[str]:
        """Извлечение навыков из данных вакансии"""
        skills = set()

        # Из ключевых навыков от HH
        if 'key_skills' in vacancy_data:
            skills.update([skill.lower() for skill in vacancy_data['key_skills']])

        # Из описания
        description = vacancy_data.get('description', '')
        text_analysis = self.analyze_vacancy_text(description)

        # Добавляем технологии из анализа
        for tech_category in text_analysis.get('technologies', {}):
            skills.update(self.tech_keywords.get(tech_category, []))

        # Добавляем ключевые слова
        for keyword, _ in text_analysis.get('keywords', [])[:10]:
            if len(keyword) > 3:  # Фильтруем слишком короткие слова
                skills.add(keyword)

        return sorted(list(skills))

    def generate_vacancy_summary(self, vacancy_data: Dict) -> Dict[str, Any]:
        """Генерация сводки по вакансии"""
        analysis = self.analyze_vacancy_text(
            vacancy_data.get('description', '') + ' ' + vacancy_data.get('title', '')
        )

        skills = self.extract_skills_for_vacancy(vacancy_data)

        summary = {
            'title': vacancy_data.get('title', ''),
            'company': vacancy_data.get('company', ''),
            'experience_level': analysis['experience_level'],
            'technologies': list(set([tech for tech, _ in analysis.get('top_nouns', [])[:5]] + skills[:10])),
            'key_requirements': analysis['keywords'][:5],
            'has_salary': analysis['salary_indicator'],
            'sentiment': analysis['sentiment'],
            'readability': analysis['readability_score'],
            'analysis_timestamp': analysis['analyzed_at']
        }

        # Добавляем рекомендации
        summary['recommendations'] = self._generate_recommendations(summary)

        return summary

    def _generate_recommendations(self, summary: Dict) -> List[str]:
        """Генерация рекомендаций на основе анализа"""
        recommendations = []

        if summary['readability'] < 0.5:
            recommendations.append("Описание вакансии сложно для восприятия. Рекомендуется упростить текст.")

        if not summary['has_salary']:
            recommendations.append(
                "Рекомендуется указать информацию о зарплате для привлечения большего числа кандидатов.")

        if len(summary['technologies']) < 3:
            recommendations.append("Рекомендуется более четко указать требуемые технологии и навыки.")

        if summary['sentiment'] == 'negative':
            recommendations.append(
                "Тон описания может отпугивать кандидатов. Рекомендуется сделать текст более позитивным.")

        return recommendations


# Синглтон для глобального использования
_nlp_analyzer_instance = None


def get_nlp_analyzer(use_cache=True) -> NLPAnalyzer:
    """Получить экземпляр анализатора (синглтон)"""
    global _nlp_analyzer_instance
    if _nlp_analyzer_instance is None:
        _nlp_analyzer_instance = NLPAnalyzer(use_cache=use_cache)
    return _nlp_analyzer_instance