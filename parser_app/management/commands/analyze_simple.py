# parser_app/management/commands/analyze_simple.py - исправьте
from django.core.management.base import BaseCommand
from parser_app.models import Vacancy
from collections import Counter
import re
import json
from datetime import datetime  # добавьте импорт


class Command(BaseCommand):
    help = 'Простой анализ вакансий'

    def add_arguments(self, parser):
        parser.add_argument('--export', type=str, help='Экспорт в JSON')
        parser.add_argument('--stats', action='store_true', help='Показать статистику')

    def handle(self, *args, **options):
        vacancies = Vacancy.objects.all()

        self.stdout.write(f"📊 Анализ {vacancies.count()} вакансий")

        if vacancies.count() == 0:
            self.stdout.write("❌ Нет данных для анализа")
            return

        # Базовая статистика
        stats = {
            'total': vacancies.count(),
            'companies': vacancies.values('company').distinct().count(),
            'cities': vacancies.values('city').distinct().count(),
            'analyzed_at': datetime.now().isoformat()
        }

        # Анализ зарплат
        salaries = []
        salary_data = []

        for v in vacancies:
            if v.salary:
                numbers = re.findall(r'\d+', v.salary)
                if numbers:
                    avg = sum(map(int, numbers)) / len(numbers)
                    salaries.append(avg)
                    salary_data.append({
                        'title': v.title,
                        'salary': v.salary,
                        'numeric': avg,
                        'company': v.company,
                        'city': v.city
                    })

        if salaries:
            stats['with_salary'] = len(salaries)
            stats['avg_salary'] = int(sum(salaries) / len(salaries))
            stats['min_salary'] = int(min(salaries))
            stats['max_salary'] = int(max(salaries))
            stats['salary_percentage'] = (len(salaries) / vacancies.count()) * 100

        # Топ компаний
        top_companies = dict(Counter(v.company for v in vacancies).most_common(10))

        # Топ городов
        top_cities = dict(Counter(v.city for v in vacancies).most_common(10))

        # Вывод статистики
        if options['stats']:
            self.stdout.write("\n📈 СТАТИСТИКА АНАЛИЗА:")
            self.stdout.write(f"   Всего вакансий: {stats['total']}")
            self.stdout.write(f"   Уникальных компаний: {stats['companies']}")
            self.stdout.write(f"   Уникальных городов: {stats['cities']}")

            if 'with_salary' in stats:
                self.stdout.write(f"\n💰 Анализ зарплат:")
                self.stdout.write(f"   С зарплатой: {stats['with_salary']} ({stats['salary_percentage']:.1f}%)")
                self.stdout.write(f"   Средняя зарплата: {stats['avg_salary']} ₽")
                self.stdout.write(f"   Диапазон: {stats['min_salary']} - {stats['max_salary']} ₽")

            self.stdout.write(f"\n🏢 Топ компаний:")
            for company, count in list(top_companies.items())[:5]:
                self.stdout.write(f"   {company}: {count}")

            self.stdout.write(f"\n🏙️  Топ городов:")
            for city, count in list(top_cities.items())[:5]:
                self.stdout.write(f"   {city}: {count}")

        # Экспорт
        if options['export']:
            data = {
                'stats': stats,
                'top_companies': top_companies,
                'top_cities': top_cities,
                'salary_data': salary_data[:50],
                'vacancies_count': vacancies.count(),
            }

            with open(options['export'], 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

            self.stdout.write(self.style.SUCCESS(f"💾 Экспортировано в {options['export']}"))

        self.stdout.write(self.style.SUCCESS("\n✅ Анализ завершен!"))