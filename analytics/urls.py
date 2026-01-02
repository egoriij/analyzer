# analytics/urls.py
from django.urls import path
from . import views

urlpatterns = [
    path('dashboard/', views.dashboard_view, name='analytics_dashboard'),
    path('api/skills/', views.skills_chart, name='skills_chart'),
    path('api/salary-trends/', views.salary_trends, name='salary_trends'),
    path('api/experience/', views.experience_distribution, name='experience_chart'),
    path('api/geography/', views.geography_map, name='geography_chart'),
    path('api/stats/', views.global_stats, name='global_stats'),
]