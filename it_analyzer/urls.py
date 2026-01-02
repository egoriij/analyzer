# it_analyzer/urls.py (главный файл) - проверьте, есть ли у вас этот файл
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('parser_app.urls')),  # Подключаем маршруты parser_app
    path('analytics/', include('analytics.urls')),  # Если есть analytics приложение
]