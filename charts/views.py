from django.shortcuts import render
from django.http import JsonResponse
from parser_app.models import Vacancy
from django.db.models import Count, Avg, Q
from datetime import datetime, timedelta
import json


def skills_chart(request):
    """Круговая диаграмма популярности навыков"""
    vacancies = Vacancy.objects.all()

    # Собираем статистику по навыкам
    skills_counter = {}
    for vacancy in vacancies:
        if vacancy.key_skills:
            for skill in vacancy.key_skills:
                if skill in skills_counter:
                    skills_counter[skill] += 1
                else:
                    skills_counter[skill] = 1

    # Сортируем и берем топ-10
    top_skills = dict(sorted(skills_counter.items(),
                             key=lambda x: x[1],
                             reverse=True)[:10])

    return JsonResponse({
        'labels': list(top_skills.keys()),
        'values': list(top_skills.values())
    })


def salary_trends(request):
    """Линейный график динамики зарплат"""
    # Группируем по месяцам
    vacancies = Vacancy.objects.exclude(
        Q(salary_from__isnull=True) | Q(salary_to__isnull=True)
    )

    monthly_data = vacancies.extra(
        select={'month': "strftime('%%Y-%%m', published_at)"}
    ).values('month').annotate(
        avg_salary=Avg('salary_mid'),
        count=Count('id')
    ).order_by('month')

    return JsonResponse({
        'months': [d['month'] for d in monthly_data],
        'avg_salaries': [float(d['avg_salary']) if d['avg_salary'] else 0
                         for d in monthly_data],
        'counts': [d['count'] for d in monthly_data]
    })


def experience_distribution(request):
    """Столбчатая диаграмма распределения по уровню опыта"""
    experience_stats = Vacancy.objects.values('experience_level').annotate(
        count=Count('id')
    ).order_by('count')

    return JsonResponse({
        'levels': [d['experience_level'] or 'Не указан'
                   for d in experience_stats],
        'counts': [d['count'] for d in experience_stats]
    })


def geography_map(request):
    """Географическое распределение вакансий"""
    city_stats = Vacancy.objects.values('city').annotate(
        count=Count('id'),
        avg_salary=Avg('salary_mid')
    ).exclude(city__isnull=True).order_by('-count')[:20]

    return JsonResponse({
        'cities': [d['city'] for d in city_stats],
        'counts': [d['count'] for d in city_stats],
        'salaries': [float(d['avg_salary']) if d['avg_salary'] else 0
                     for d in city_stats]
    })