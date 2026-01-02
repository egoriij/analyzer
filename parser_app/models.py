# parser_app/models.py - ПОЛНАЯ РАБОЧАЯ МОДЕЛЬ
from django.db import models


class Vacancy(models.Model):
    title = models.CharField(max_length=255, verbose_name="Название вакансии")
    company = models.CharField(max_length=255, verbose_name="Компания")
    salary = models.CharField(max_length=100, blank=True, null=True, verbose_name="Зарплата")
    city = models.CharField(max_length=100, verbose_name="Город")
    description = models.TextField(blank=True, null=True, verbose_name="Описание")
    url = models.URLField(verbose_name="Ссылка")
    source = models.CharField(max_length=50, default='hh', verbose_name="Источник")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата добавления")
    published_at = models.DateTimeField(null=True, blank=True, verbose_name="Дата публикации")

    sentiment = models.CharField(max_length=20, blank=True, null=True)
    experience_level = models.CharField(max_length=50, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    skills = models.TextField(blank=True, null=True)

    # Для анализа
    experience_level = models.CharField(max_length=50, blank=True, null=True, verbose_name="Уровень опыта")
    skills = models.TextField(blank=True, null=True, verbose_name="Навыки (JSON)")

    def __str__(self):
        return f"{self.title} - {self.company}"

    class Meta:
        verbose_name = 'Вакансия'
        verbose_name_plural = 'Вакансии'
        ordering = ['-created_at']