# analytics/views.py
from django.shortcuts import render
from django.http import JsonResponse
from django.db.models import Count, Avg, Q
from datetime import datetime, timedelta
import json


def dashboard_view(request):
    """Главная страница аналитики"""
    return render(request, 'analytics/dashboard.html')


def skills_chart(request):
    """API для данных по навыкам"""
    from parser_app.models import Vacancy

    vacancies = Vacancy.objects.all()[:100]  # Ограничим для теста

    skills_counter = {}
    for vacancy in vacancies:
        if vacancy.key_skills:
            for skill in vacancy.key_skills:
                skills_counter[skill] = skills_counter.get(skill, 0) + 1

    # Топ-10 навыков
    top_skills = dict(sorted(skills_counter.items(),
                             key=lambda x: x[1],
                             reverse=True)[:10])

    # Если данных нет, вернем тестовые
    if not top_skills:
        top_skills = {
            'Python': 45,
            'JavaScript': 38,
            'SQL': 32,
            'Django': 28,
            'React': 25,
            'Docker': 22,
            'Git': 20,
            'Linux': 18,
            'AWS': 15,
            'Kubernetes': 12
        }

    return JsonResponse({
        'labels': list(top_skills.keys()),
        'values': list(top_skills.values())
    })


def salary_trends(request):
    """API для данных по зарплатам"""
    # Тестовые данные (пока нет реальных)
    months = ['Янв', 'Фев', 'Мар', 'Апр', 'Май', 'Июн']
    avg_salaries = [120000, 125000, 130000, 128000, 135000, 140000]
    counts = [85, 92, 105, 98, 110, 115]

    return JsonResponse({
        'months': months,
        'avg_salaries': avg_salaries,
        'counts': counts
    })


def experience_distribution(request):
    """API для распределения по опыту"""
    # Тестовые данные
    return JsonResponse({
        'levels': ['Junior', 'Middle', 'Senior', 'Не указан'],
        'counts': [120, 350, 180, 50]
    })


def geography_map(request):
    """API для географического распределения"""
    return JsonResponse({
        'cities': ['Москва', 'Санкт-Петербург', 'Новосибирск', 'Екатеринбург', 'Казань'],
        'counts': [450, 280, 95, 75, 60],
        'salaries': [150000, 135000, 110000, 105000, 100000]
    })


def global_stats(request):
    """API для общей статистики"""
    from parser_app.models import Vacancy

    total_vacancies = Vacancy.objects.count() or 700
    # Тестовые данные если нет реальных
    if total_vacancies == 0:
        total_vacancies = 700

    return JsonResponse({
        'total_vacancies': total_vacancies,
        'avg_salary': 135000,
        'total_skills': 25,
        'total_cities': 15
    })