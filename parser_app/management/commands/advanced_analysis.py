# parser_app/management/commands/advanced_analysis.py
from django.core.management.base import BaseCommand
from parser_app.models import Vacancy
import pandas as pd
import numpy as np
import json
from datetime import datetime, timedelta
import matplotlib

matplotlib.use('Agg')  # Для серверного использования
import matplotlib.pyplot as plt


class Command(BaseCommand):
    help = 'Расширенный анализ данных с Pandas и визуализация'

    def add_arguments(self, parser):
        parser.add_argument('--trends', action='store_true', help='Анализ трендов')
        parser.add_argument('--geography', action='store_true', help='Географический анализ')
        parser.add_argument('--skills-trend', action='store_true', help='Тренды навыков')
        parser.add_argument('--salary-predict', action='store_true', help='Предсказание зарплат')
        parser.add_argument('--visualize', type=str, help='Создать графики (pie, bar, line, scatter)')
        parser.add_argument('--output-dir', type=str, default='analysis_output', help='Папка для результатов')

    def handle(self, *args, **options):
        # Загружаем данные
        vacancies = Vacancy.objects.all()
        df = self._prepare_dataframe(vacancies)

        self.stdout.write(f"📊 Загружено {len(df)} вакансий")

        # Создаем папку для результатов
        import os
        output_dir = options['output_dir']
        os.makedirs(output_dir, exist_ok=True)

        # Анализ трендов
        if options['trends']:
            self._analyze_trends(df, output_dir)

        # Географический анализ
        if options['geography']:
            self._analyze_geography(df, output_dir)

        # Тренды навыков
        if options['skills_trend']:
            self._analyze_skills_trends(df, output_dir)

        # Предсказание зарплат
        if options['salary_predict']:
            self._predict_salaries(df, output_dir)

        # Визуализация
        if options['visualize']:
            self._create_visualizations(df, options['visualize'], output_dir)

    def _prepare_dataframe(self, vacancies):
        """Подготовка DataFrame"""
        data = []

        for v in vacancies:
            row = {
                'id': v.id,
                'title': v.title,
                'company': v.company,
                'salary': v.salary or '',
                'city': v.city or '',
                'description': v.description or '',
                'created_at': v.created_at,
                'experience_level': v.experience_level or 'unknown',
                'word_count': v.word_count or 0,
            }
            data.append(row)

        df = pd.DataFrame(data)

        # Преобразуем даты
        if not df.empty:
            df['created_at'] = pd.to_datetime(df['created_at'])
            df['month'] = df['created_at'].dt.to_period('M')
            df['salary_numeric'] = df['salary'].apply(self._extract_salary_number)

        return df

    def _analyze_trends(self, df, output_dir):
        """Анализ трендов"""
        self.stdout.write("\n📈 АНАЛИЗ ТРЕНДОВ")

        if df.empty:
            self.stdout.write("   Нет данных для анализа")
            return

        # Тренды по месяцам
        monthly_trends = df.groupby('month').agg({
            'id': 'count',
            'salary_numeric': 'mean'
        }).rename(columns={'id': 'vacancy_count'})

        # Сохраняем в CSV
        monthly_trends.to_csv(f'{output_dir}/monthly_trends.csv')

        self.stdout.write(f"✅ Сохранено: {output_dir}/monthly_trends.csv")

        # Визуализация
        plt.figure(figsize=(12, 6))

        ax1 = plt.subplot(2, 1, 1)
        monthly_trends['vacancy_count'].plot(kind='bar', ax=ax1, color='skyblue')
        ax1.set_title('Количество вакансий по месяцам')
        ax1.set_ylabel('Количество')

        ax2 = plt.subplot(2, 1, 2)
        monthly_trends['salary_numeric'].plot(kind='line', ax=ax2, color='green', marker='o')
        ax2.set_title('Средняя зарплата по месяцам')
        ax2.set_ylabel('Зарплата (₽)')

        plt.tight_layout()
        plt.savefig(f'{output_dir}/trends_chart.png', dpi=300)
        plt.close()

        self.stdout.write(f"✅ Сохранено: {output_dir}/trends_chart.png")

    def _extract_salary_number(self, salary_text):
        """Извлечение числа из зарплаты"""
        if not salary_text or pd.isna(salary_text):
            return np.nan

        import re
        numbers = re.findall(r'\d+', str(salary_text))

        if numbers:
            numbers = list(map(int, numbers))
            avg = sum(numbers) / len(numbers)

            # Если зарплата в тыс., умножаем на 1000
            if 'тыс' in str(salary_text).lower():
                avg *= 1000

            return avg

        return np.nan