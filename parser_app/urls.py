# parser_app/urls.py
from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('analysis/<str:cache_key>/', views.analysis_view, name='analysis'),
    path('api/analysis/<str:cache_key>/', views.analysis_json, name='analysis_json'),
    path('clear-cache/', views.clear_cache, name='clear_cache'),
    path('all/', views.all_analysis, name='all_analysis'),
]