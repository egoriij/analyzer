# parser_app/views.py
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.cache import cache_page
import redis
import pickle
from collections import Counter
from datetime import datetime
import json
import hashlib
import json
from django.core.serializers.json import DjangoJSONEncoder


def init_redis():
    """Инициализация Redis"""
    try:
        redis_client = redis.Redis(
            host='localhost',
            port=6379,
            db=0,
            decode_responses=False,
            socket_connect_timeout=5
        )
        redis_client.ping()
        return redis_client
    except:
        return None


def get_cache_keys():
    """Получить все ключи кеша"""
    redis_client = init_redis()
    if not redis_client:
        return []

    try:
        keys = redis_client.keys("hh_parser:*")
        return [k.decode('utf-8') for k in keys]
    except:
        return []


def get_cached_data(key):
    """Получить данные по ключу"""
    redis_client = init_redis()
    if not redis_client:
        return None

    try:
        data = redis_client.get(key)
        if data:
            return pickle.loads(data)
    except:
        pass
    return None


def analyze_vacancies(vacancies):
    """Анализ вакансий"""
    if not vacancies:
        return {}

    all_skills = []
    levels = Counter()
    stacks = Counter()
    cities = Counter()
    companies = Counter()
    salary_ranges = []

    for vacancy in vacancies:
        # Навыки
        skills = vacancy.get('skills', [])
        all_skills.extend(skills)

        # Уровни
        level = vacancy.get('experience_level', 'Не указан')
        levels[level] += 1

        # Стек технологий
        tech_stack = vacancy.get('tech_stack', [])
        for tech in tech_stack:
            stacks[tech] += 1

        # Города
        city = vacancy.get('city', 'Не указан')
        cities[city] += 1

        # Компании
        company = vacancy.get('company', 'Не указана')
        companies[company] += 1

        # Анализ зарплат (если есть)
        salary = vacancy.get('salary', '')
        if salary and 'от' in salary.lower():
            try:
                # Пытаемся извлечь числовое значение
                import re
                nums = re.findall(r'\d+', salary)
                if nums:
                    salary_ranges.append(int(nums[0]))
            except:
                pass

    # Топы
    top_skills = Counter(all_skills).most_common(20)
    top_stacks = stacks.most_common(15)
    top_cities = cities.most_common(10)
    top_companies = companies.most_common(10)

    # Статистика зарплат
    salary_stats = {}
    if salary_ranges:
        salary_stats = {
            'min': min(salary_ranges),
            'max': max(salary_ranges),
            'avg': sum(salary_ranges) / len(salary_ranges),
            'count': len(salary_ranges)
        }

    return {
        'total_vacancies': len(vacancies),
        'top_skills': top_skills,
        'levels_distribution': dict(levels.most_common()),
        'top_stacks': top_stacks,
        'top_cities': top_cities,
        'top_companies': top_companies,
        'salary_stats': salary_stats,
        'last_updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }


# Основные views
def dashboard(request):
    """Главная страница с выбором анализа"""
    cache_keys = get_cache_keys()

    # Группируем по запросам
    queries = {}
    for key in cache_keys:
        # Извлекаем запрос из ключа (формат: hh_parser:hash)
        parts = key.split(':')
        if len(parts) > 1:
            hash_part = parts[1]
            # Пробуем найти данные для показа названия
            data = get_cached_data(key)
            if data and len(data) > 0:
                first_vacancy = data[0] if data else {}
                query_from_title = first_vacancy.get('title', '').split()[0] + '...'
                queries[key] = {
                    'name': f"Запрос {hash_part[:8]}... ({len(data)} вакансий)",
                    'preview': query_from_title,
                    'count': len(data)
                }

    return render(request, 'parser_app/dashboard.html', {
        'queries': queries,
        'redis_connected': len(cache_keys) > 0
    })


def analysis_view(request, cache_key):
    """Детальный анализ конкретного кеша"""
    vacancies = get_cached_data(cache_key)

    if not vacancies:
        return render(request, 'parser_app/error.html', {
            'error': 'Данные не найдены в кеше'
        })

    analysis = analyze_vacancies(vacancies)

    return render(request, 'parser_app/analysis.html', {
        'cache_key': cache_key,
        'vacancies': vacancies[:20],  # Первые 20 для предпросмотра
        'analysis': analysis,
        'total_vacancies': len(vacancies)
    })


def analysis_json(request, cache_key):
    """API для получения анализа в JSON"""
    vacancies = get_cached_data(cache_key)

    if not vacancies:
        return JsonResponse({'error': 'Data not found'}, status=404)

    analysis = analyze_vacancies(vacancies)

    return JsonResponse({
        'status': 'success',
        'cache_key': cache_key,
        'analysis': analysis,
        'sample_vacancies': vacancies[:5]
    })


def clear_cache(request):
    """Очистка кеша"""
    redis_client = init_redis()
    if redis_client:
        keys = redis_client.keys("hh_parser:*")
        if keys:
            redis_client.delete(*keys)
            message = f"Очищено {len(keys)} записей кеша"
        else:
            message = "Кеш уже пустой"
    else:
        message = "Redis не подключен"

    return JsonResponse({'message': message})


def analyze_vacancies(vacancies):
    """Анализ вакансий и подготовка данных для графиков"""
    if not vacancies:
        return {
            'top_skills': {},
            'levels_distribution': {},
            'top_stacks': {},
            'top_cities': {},
            'last_updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }

    from collections import Counter

    all_skills = []
    levels = Counter()
    stacks = Counter()
    cities = Counter()

    for vacancy in vacancies:
        # Навыки
        skills = vacancy.get('skills', [])
        all_skills.extend(skills)

        # Уровни
        level = vacancy.get('experience_level', 'Не указан')
        levels[level] += 1

        # Стек технологий
        tech_stack = vacancy.get('tech_stack', [])
        for tech in tech_stack:
            stacks[tech] += 1

        # Города
        city = vacancy.get('city', 'Не указан')
        if city:
            cities[city] += 1

    # Берем топ-15 навыков
    top_skills_dict = {}
    if all_skills:
        top_skills = Counter(all_skills).most_common(15)
        top_skills_dict = dict(top_skills)

    # Берем топ-10 технологий
    top_stacks_dict = {}
    if stacks:
        top_stacks = stacks.most_common(10)
        top_stacks_dict = dict(top_stacks)

    # Берем топ-10 городов
    top_cities_dict = {}
    if cities:
        top_cities = cities.most_common(10)
        top_cities_dict = dict(top_cities)

    return {
        'top_skills': top_skills_dict,
        'levels_distribution': dict(levels),
        'top_stacks': top_stacks_dict,
        'top_cities': top_cities_dict,
        'last_updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }

def all_analysis(request):
    """Сводный анализ всех кешей"""
    redis_client = init_redis()
    if not redis_client:
        return render(request, 'parser_app/error.html', {
            'error': 'Redis не подключен'
        })

    try:
        # Получаем все ключи
        cache_keys = redis_client.keys("hh_parser:*")
        all_vacancies = []

        for key in cache_keys:
            key_str = key.decode('utf-8') if isinstance(key, bytes) else key
            vacancies = get_cached_data(key_str)
            if vacancies:
                all_vacancies.extend(vacancies)

        if not all_vacancies:
            return render(request, 'parser_app/error.html', {
                'error': 'Нет данных для анализа. Запустите парсер с параметром --use-cache'
            })

        analysis = analyze_vacancies(all_vacancies)

        # Преобразуем словари в списки для итерации в шаблоне
        from collections import Counter

        top_skills_items = []
        if analysis.get('top_skills'):
            # Сортируем навыки по убыванию
            sorted_skills = sorted(analysis['top_skills'].items(), key=lambda x: x[1], reverse=True)
            top_skills_items = sorted_skills[:20]

        top_cities_items = []
        if analysis.get('top_cities'):
            sorted_cities = sorted(analysis['top_cities'].items(), key=lambda x: x[1], reverse=True)
            top_cities_items = sorted_cities[:10]

        top_stacks_items = []
        if analysis.get('top_stacks'):
            sorted_stacks = sorted(analysis['top_stacks'].items(), key=lambda x: x[1], reverse=True)
            top_stacks_items = sorted_stacks[:10]

        context = {
            'analysis': analysis,
            'total_datasets': len(cache_keys),
            'total_vacancies': len(all_vacancies),
            'skill_count': len(analysis.get('top_skills', {})),
            'city_count': len(analysis.get('top_cities', {})),
            'top_skills_items': top_skills_items,
            'top_cities_items': top_cities_items,
            'top_stacks_items': top_stacks_items,
        }

        return render(request, 'parser_app/all_analysis_fixed.html', context)

    except Exception as e:
        import traceback
        print(f"Ошибка в all_analysis: {str(e)}")
        print(traceback.format_exc())
        return render(request, 'parser_app/error.html', {
            'error': f'Ошибка при анализе данных: {str(e)}'
        })


def dashboard(request):
    """Главная страница с выбором анализа"""
    redis_client = init_redis()
    cache_keys = redis_client.keys("hh_parser:*") if redis_client else []

    # Группируем по запросам
    queries = {}
    total_vacancies_count = 0

    for key in cache_keys:
        key_str = key.decode('utf-8') if isinstance(key, bytes) else key
        # Извлекаем запрос из ключа (формат: hh_parser:hash)
        parts = key_str.split(':')
        if len(parts) > 1:
            hash_part = parts[1]
            # Пробуем найти данные для показа названия
            data = get_cached_data(key_str)
            if data:
                # Создаем осмысленное имя
                if data and len(data) > 0:
                    first_vacancy = data[0]
                    query_name = first_vacancy.get('title', '')
                    if len(query_name) > 30:
                        query_name = query_name[:30] + '...'
                    elif not query_name:
                        query_name = f"Запрос {hash_part[:8]}..."

                    queries[key_str] = {
                        'name': query_name,
                        'preview': f"Парсинг от {data[0].get('parsed_at', '')[:10] if data else 'неизвестно'}",
                        'count': len(data)
                    }
                    total_vacancies_count += len(data)

    return render(request, 'parser_app/dashboard.html', {
        'queries': queries,
        'redis_connected': bool(redis_client),
        'total_vacancies_count': total_vacancies_count
    })


def analysis_view(request, cache_key):
    """Детальный анализ конкретного кеша"""
    vacancies = get_cached_data(cache_key)

    if not vacancies:
        return render(request, 'parser_app/error.html', {
            'error': 'Данные не найдены в кеше'
        })

    try:
        analysis = analyze_vacancies(vacancies)

        return render(request, 'parser_app/analysis.html', {
            'cache_key': cache_key,
            'vacancies': vacancies[:10],  # Первые 10 для предпросмотра
            'analysis': analysis,
            'total_vacancies': len(vacancies)
        })

    except Exception as e:
        return render(request, 'parser_app/error.html', {
            'error': f'Ошибка при анализе данных: {str(e)}'
        })