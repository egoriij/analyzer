# parser_app/management/commands/analyze_nlp.py
from django.core.management.base import BaseCommand
from parser_app.models import Vacancy
from parser_app.nlp_analyzer import get_nlp_analyzer
import json
from datetime import datetime
import pandas as pd
import numpy as np


class Command(BaseCommand):
    help = 'NLP анализ вакансий с использованием Pandas'

    def add_arguments(self, parser):
        parser.add_argument('--vacancy-id', type=int, help='ID вакансии для анализа')
        parser.add_argument('--all', action='store_true', help='Проанализировать все вакансии')
        parser.add_argument('--limit', type=int, default=100, help='Лимит вакансий для анализа')
        parser.add_argument('--update', action='store_true', help='Обновить NLP поля в базе данных')
        parser.add_argument('--stats', action='store_true', help='Показать статистику анализа')
        parser.add_argument('--export', type=str, help='Экспортировать результаты в файл JSON')
        parser.add_argument('--export-csv', type=str, help='Экспортировать результаты в CSV')
        parser.add_argument('--analyze-skills', action='store_true', help='Детальный анализ навыков')
        parser.add_argument('--salary-analysis', action='store_true', help='Анализ зарплат')
        parser.add_argument('--correlation', action='store_true', help='Корреляционный анализ')

    def handle(self, *args, **options):
        nlp_analyzer = get_nlp_analyzer()

        # Создаем DataFrame из вакансий
        vacancies = Vacancy.objects.all()[:options['limit']]

        # Конвертируем в DataFrame
        df = self._vacancies_to_dataframe(vacancies)

        self.stdout.write(f"📊 Загружено {len(df)} вакансий в DataFrame")
        self.stdout.write(f"📋 Колонки: {', '.join(df.columns)}")

        # Анализ конкретной вакансии
        if options['vacancy_id']:
            self._analyze_single_vacancy(df, nlp_analyzer, options)

        # Анализ всех вакансий
        elif options['all'] or options['stats']:
            self._analyze_batch(df, nlp_analyzer, options)

        # Анализ навыков с Pandas
        if options['analyze_skills']:
            self._analyze_skills_pandas(df, nlp_analyzer)

        # Анализ зарплат
        if options['salary_analysis']:
            self._analyze_salaries_pandas(df)

        # Корреляционный анализ
        if options['correlation']:
            self._correlation_analysis(df)

        # Экспорт результатов
        if options['export_csv']:
            self._export_to_csv(df, options['export_csv'])

        if options['export']:
            self._export_to_json(df, nlp_analyzer, options['export'])

    def _vacancies_to_dataframe(self, vacancies):
        """Конвертация вакансий в DataFrame"""
        data = []

        for v in vacancies:
            row = {
                'id': v.id,
                'title': v.title,
                'company': v.company,
                'salary': v.salary or '',
                'city': v.city or '',
                'description': v.description or '',
                'skills': v.skills or '',
                'url': v.url,
                'created_at': v.created_at,
                'published_at': v.published_at,
                'experience_level': v.experience_level or '',
                'sentiment': v.sentiment or '',
                'readability_score': v.readability_score or 0,
                'word_count': v.word_count or 0,
            }

            if v.nlp_analysis:
                try:
                    nlp_data = json.loads(v.nlp_analysis) if isinstance(v.nlp_analysis, str) else v.nlp_analysis
                    row.update({
                        'nlp_technologies': json.dumps(nlp_data.get('technologies', {}), ensure_ascii=False),
                        'salary_mentioned': nlp_data.get('salary_mentioned', False),
                    })
                except:
                    pass

            data.append(row)

        return pd.DataFrame(data)

    def _analyze_single_vacancy(self, df, nlp_analyzer, options):
        """Анализ одной вакансии"""
        vacancy_id = options['vacancy_id']

        if vacancy_id not in df['id'].values:
            self.stdout.write(self.style.ERROR(f"❌ Вакансия с ID {vacancy_id} не найдена"))
            return

        row = df[df['id'] == vacancy_id].iloc[0]

        self.stdout.write(f"🔍 Анализ вакансии #{vacancy_id}: {row['title']}")
        self.stdout.write("-" * 50)

        text = row['description']
        analysis = nlp_analyzer.analyze_vacancy_text(text)

        # Показываем анализ
        self.stdout.write("📊 Результаты NLP анализа:")
        self.stdout.write(f"   Уровень опыта: {analysis.get('experience_level', 'unknown')}")
        self.stdout.write(f"   Тональность: {analysis.get('sentiment', 'neutral')}")
        self.stdout.write(f"   Читаемость: {analysis.get('readability_score', 0):.2f}")
        self.stdout.write(f"   Количество слов: {analysis.get('word_count', 0)}")

        # Технологии
        if analysis.get('technologies'):
            self.stdout.write("   Технологии:")
            for tech, count in analysis['technologies'].items():
                self.stdout.write(f"     • {tech}: {count}")

    def _analyze_batch(self, df, nlp_analyzer, options):
        """Анализ пакета вакансий с Pandas"""
        self.stdout.write(f"\n📈 ПАНДАС-АНАЛИЗ {len(df)} ВАКАНСИЙ")
        self.stdout.write("=" * 60)

        # 1. Базовая статистика
        self.stdout.write("\n1. 📊 БАЗОВАЯ СТАТИСТИКА:")
        self.stdout.write(f"   Всего вакансий: {len(df)}")
        self.stdout.write(f"   Уникальных компаний: {df['company'].nunique()}")
        self.stdout.write(f"   Уникальных городов: {df['city'].nunique()}")
        self.stdout.write(f"   Средняя длина описания: {df['word_count'].mean():.0f} слов")

        # 2. Анализ зарплат
        self.stdout.write("\n2. 💰 АНАЛИЗ ЗАРПЛАТ:")
        # Извлекаем цифры из зарплат
        salary_numeric = df['salary'].apply(self._extract_salary_number)
        salary_numeric = salary_numeric[salary_numeric > 0]

        if len(salary_numeric) > 0:
            self.stdout.write(
                f"   Вакансий с зарплатой: {len(salary_numeric)} ({len(salary_numeric) / len(df) * 100:.1f}%)")
            self.stdout.write(f"   Медианная зарплата: {salary_numeric.median():,.0f} ₽")
            self.stdout.write(f"   Средняя зарплата: {salary_numeric.mean():,.0f} ₽")
            self.stdout.write(f"   Минимальная: {salary_numeric.min():,.0f} ₽")
            self.stdout.write(f"   Максимальная: {salary_numeric.max():,.0f} ₽")
        else:
            self.stdout.write("   Нет данных о зарплатах")

        # 3. Распределение по городам
        self.stdout.write("\n3. 🏙️  РАСПРЕДЕЛЕНИЕ ПО ГОРОДАМ:")
        city_counts = df['city'].value_counts()
        for city, count in city_counts.head(5).items():
            percentage = (count / len(df)) * 100
            self.stdout.write(f"   {city}: {count} ({percentage:.1f}%)")

        # 4. Топ компаний
        self.stdout.write("\n4. 🏢 ТОП КОМПАНИЙ:")
        company_counts = df['company'].value_counts()
        for company, count in company_counts.head(5).items():
            self.stdout.write(f"   {company}: {count} вакансий")

    def _analyze_skills_pandas(self, df, nlp_analyzer):
        """Анализ навыков с использованием Pandas"""
        self.stdout.write(f"\n🔧 ПАНДАС-АНАЛИЗ НАВЫКОВ")
        self.stdout.write("=" * 60)

        # Извлекаем навыки из всех вакансий
        all_skills = []

        for _, row in df.iterrows():
            text = row['description']
            if pd.notna(text) and text:
                analysis = nlp_analyzer.analyze_vacancy_text(text)
                skills = analysis.get('technologies', {})
                all_skills.extend(list(skills.keys()))

        # Создаем Series для анализа
        skills_series = pd.Series(all_skills)

        if len(skills_series) > 0:
            skills_stats = skills_series.value_counts()

            self.stdout.write(f"   Всего навыков найдено: {len(skills_series)}")
            self.stdout.write(f"   Уникальных навыков: {skills_series.nunique()}")

            self.stdout.write("\n   ТОП-15 НАВЫКОВ:")
            for skill, count in skills_stats.head(15).items():
                percentage = (count / len(df)) * 100
                self.stdout.write(f"     {skill}: {count} ({percentage:.1f}% вакансий)")

            # Анализ по городам
            self.stdout.write("\n   НАВЫКИ ПО ГОРОДАМ:")
            city_skills = {}

            for city in df['city'].unique():
                if pd.notna(city):
                    city_vacancies = df[df['city'] == city]
                    city_skill_list = []

                    for _, row in city_vacancies.iterrows():
                        text = row['description']
                        if pd.notna(text) and text:
                            analysis = nlp_analyzer.analyze_vacancy_text(text)
                            skills = analysis.get('technologies', {})
                            city_skill_list.extend(list(skills.keys()))

                    if city_skill_list:
                        top_skill = pd.Series(city_skill_list).value_counts().index[0]
                        city_skills[city] = top_skill

            for city, skill in list(city_skills.items())[:5]:
                self.stdout.write(f"     {city}: {skill}")

    def _analyze_salaries_pandas(self, df):
        """Анализ зарплат с Pandas"""
        self.stdout.write(f"\n💰 ПАНДАС-АНАЛИЗ ЗАРПЛАТ")
        self.stdout.write("=" * 60)

        # Извлекаем зарплаты
        df['salary_numeric'] = df['salary'].apply(self._extract_salary_number)
        df_with_salary = df[df['salary_numeric'] > 0]

        if len(df_with_salary) == 0:
            self.stdout.write("   Нет данных о зарплатах")
            return

        self.stdout.write(f"   Анализируем {len(df_with_salary)} вакансий с зарплатой")

        # 1. Распределение зарплат
        self.stdout.write("\n   1. РАСПРЕДЕЛЕНИЕ ЗАРПЛАТ:")
        self.stdout.write(f"      Медиана: {df_with_salary['salary_numeric'].median():,.0f} ₽")
        self.stdout.write(f"      Среднее: {df_with_salary['salary_numeric'].mean():,.0f} ₽")
        self.stdout.write(f"      Std: {df_with_salary['salary_numeric'].std():,.0f} ₽")

        # 2. По городам
        self.stdout.write("\n   2. ЗАРПЛАТЫ ПО ГОРОДАМ:")
        city_salaries = df_with_salary.groupby('city')['salary_numeric'].agg(['count', 'median', 'mean'])
        city_salaries = city_salaries.sort_values('median', ascending=False)

        for city, row in city_salaries.head(5).iterrows():
            self.stdout.write(f"      {city}: {row['median']:,.0f} ₽ (n={row['count']})")

        # 3. По компаниям
        self.stdout.write("\n   3. ТОП КОМПАНИЙ ПО ЗАРПЛАТАМ:")
        company_salaries = df_with_salary.groupby('company')['salary_numeric'].agg(['count', 'median'])
        company_salaries = company_salaries[company_salaries['count'] >= 2].sort_values('median', ascending=False)

        for company, row in company_salaries.head(5).iterrows():
            self.stdout.write(f"      {company}: {row['median']:,.0f} ₽ (n={row['count']})")

    def _correlation_analysis(self, df):
        """Корреляционный анализ"""
        self.stdout.write(f"\n📈 КОРРЕЛЯЦИОННЫЙ АНАЛИЗ")
        self.stdout.write("=" * 60)

        # Создаем числовые признаки
        df['salary_numeric'] = df['salary'].apply(self._extract_salary_number)
        df['description_length'] = df['description'].str.len()
        df['title_length'] = df['title'].str.len()

        # Выбираем числовые колонки
        numeric_cols = ['salary_numeric', 'description_length', 'title_length',
                        'readability_score', 'word_count']
        numeric_cols = [col for col in numeric_cols if col in df.columns]

        if len(numeric_cols) < 2:
            self.stdout.write("   Недостаточно числовых данных для анализа")
            return

        numeric_df = df[numeric_cols].apply(pd.to_numeric, errors='coerce')

        # Матрица корреляций
        corr_matrix = numeric_df.corr()

        self.stdout.write("\n   МАТРИЦА КОРРЕЛЯЦИЙ:")
        for i, col1 in enumerate(corr_matrix.columns):
            for j, col2 in enumerate(corr_matrix.columns):
                if i < j:  # Только верхний треугольник
                    corr = corr_matrix.iloc[i, j]
                    if abs(corr) > 0.3:  # Показываем только значимые
                        self.stdout.write(f"      {col1} ↔ {col2}: {corr:.3f}")

    def _extract_salary_number(self, salary_text):
        """Извлечение числа из зарплаты"""
        if not salary_text or pd.isna(salary_text):
            return 0

        # Ищем числа
        import re
        numbers = re.findall(r'\d+', str(salary_text))

        if numbers:
            # Берем среднее если диапазон
            numbers = list(map(int, numbers))
            return sum(numbers) / len(numbers)

        return 0

    def _export_to_csv(self, df, filename):
        """Экспорт в CSV"""
        df.to_csv(filename, index=False, encoding='utf-8-sig')
        self.stdout.write(self.style.SUCCESS(f"✅ Экспортировано {len(df)} строк в {filename}"))

    def _export_to_json(self, df, nlp_analyzer, filename):
        """Экспорт в JSON"""
        data = []

        for _, row in df.iterrows():
            analysis = nlp_analyzer.analyze_vacancy_text(row['description'])

            data.append({
                'id': int(row['id']),
                'title': row['title'],
                'company': row['company'],
                'salary': row['salary'],
                'city': row['city'],
                'nlp_analysis': analysis,
                'skills': nlp_analyzer.extract_skills_for_vacancy({
                    'description': row['description'],
                    'key_skills': row['skills']
                })
            })

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        self.stdout.write(self.style.SUCCESS(f"✅ Экспортировано {len(data)} вакансий в {filename}"))

    def show_help(self):
        """Показать справку"""
        self.stdout.write(self.style.HTTP_INFO("🛠️  NLP АНАЛИЗ ВАКАНСИЙ С PANDAS"))
        self.stdout.write("=" * 50)
        self.stdout.write("Доступные команды:")
        self.stdout.write("  --vacancy-id ID       Анализ конкретной вакансии")
        self.stdout.write("  --all                 Анализ всех вакансий")
        self.stdout.write("  --stats               Статистика анализа")
        self.stdout.write("  --analyze-skills      Детальный анализ навыков")
        self.stdout.write("  --salary-analysis     Анализ зарплат")
        self.stdout.write("  --correlation         Корреляционный анализ")
        self.stdout.write("  --export FILE.csv     Экспорт в CSV")
        self.stdout.write("  --export-csv FILE.csv Экспорт в CSV")
        self.stdout.write("\nПримеры:")
        self.stdout.write("  python manage.py analyze_nlp --all --analyze-skills")
        self.stdout.write("  python manage.py analyze_nlp --salary-analysis --limit 200")
        self.stdout.write("  python manage.py analyze_nlp --correlation --export-csv data.csv")