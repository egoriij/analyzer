# parser_app/firebase_manager.py
import os
import json
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class FirebaseManager:
    """Менеджер для работы с Firebase Firestore"""

    def __init__(self):
        self.db = None
        self._initialize_firebase()

    def _initialize_firebase(self):
        """Инициализация Firebase"""
        try:
            # Проверяем наличие файла с учетными данными
            cred_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                     'firebase-credentials.json')

            if not os.path.exists(cred_path):
                logger.warning(f"⚠️ Файл учетных данных не найден: {cred_path}")
                logger.info("ℹ️  Чтобы использовать Firebase:")
                logger.info("1. Скачайте firebase-credentials.json из Firebase Console")
                logger.info("2. Положите файл в корень проекта")
                return

            # Динамический импорт firebase-admin
            try:
                import firebase_admin
                from firebase_admin import credentials, firestore
            except ImportError:
                logger.error("❌ Библиотека firebase-admin не установлена")
                logger.info("Установите: pip install firebase-admin")
                return

            # Инициализация Firebase
            if not firebase_admin._apps:
                cred = credentials.Certificate(cred_path)
                firebase_admin.initialize_app(cred)
                logger.info("✅ Firebase инициализирован")

            # Инициализация Firestore
            self.db = firestore.client()
            logger.info("✅ Firestore подключен")

        except Exception as e:
            logger.error(f"❌ Ошибка инициализации Firebase: {e}")
            self.db = None

    def is_connected(self):
        """Проверка подключения"""
        return self.db is not None

    def save_vacancy(self, vacancy_data):
        """Сохранение вакансии в Firebase"""
        if not self.is_connected():
            logger.warning("Firebase не подключен, данные не сохранены")
            return None

        try:
            # Подготовка данных
            firebase_data = self._prepare_for_firebase(vacancy_data)

            # Используем external_id или создаем новый ID
            doc_id = firebase_data.get('external_id', f"vacancy_{int(datetime.now().timestamp())}")

            # Сохраняем в коллекцию 'vacancies'
            doc_ref = self.db.collection('vacancies').document(doc_id)
            doc_ref.set(firebase_data)

            logger.info(f"✅ Вакансия сохранена в Firebase: {doc_id}")
            return doc_id

        except Exception as e:
            logger.error(f"❌ Ошибка сохранения в Firebase: {e}")
            return None

    def _prepare_for_firebase(self, data):
        """Подготовка данных для Firebase"""
        prepared = {}

        for key, value in data.items():
            if value is None:
                continue

            # Преобразуем datetime в строки
            if hasattr(value, 'isoformat'):
                prepared[key] = value.isoformat()
            elif isinstance(value, (str, int, float, bool, list, dict)):
                prepared[key] = value

        # Добавляем метаданные
        prepared['firebase_imported_at'] = datetime.now().isoformat()

        return prepared

    def get_vacancies(self, limit=10):
        """Получение вакансий из Firebase"""
        if not self.is_connected():
            return []

        try:
            docs = self.db.collection('vacancies').limit(limit).stream()

            vacancies = []
            for doc in docs:
                vacancy = doc.to_dict()
                vacancy['firebase_id'] = doc.id
                vacancies.append(vacancy)

            logger.info(f"📥 Получено {len(vacancies)} вакансий из Firebase")
            return vacancies

        except Exception as e:
            logger.error(f"❌ Ошибка получения вакансий: {e}")
            return []


def get_firebase_manager():
    """Получить экземпляр менеджера"""
    return FirebaseManager()


def is_firebase_available():
    """Проверка доступности Firebase"""
    try:
        manager = FirebaseManager()
        connected = manager.is_connected()

        if connected:
            print("✅ Firebase доступен и подключен")
        else:
            print("⚠️  Firebase не подключен")
            print("   Проверьте файл firebase-credentials.json")

        return connected
    except Exception as e:
        print(f"❌ Ошибка проверки Firebase: {e}")
        return False