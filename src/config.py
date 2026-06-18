"""
Конфигурация приложения «КомиксГид».
Содержит базовые настройки Flask, SQLAlchemy и параметры безопасности.
"""
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    """Базовый класс конфигурации."""

    # Секретный ключ используется для подписи сессий и защиты от CSRF.
    SECRET_KEY = os.environ.get("SECRET_KEY", "komiksgid-secret-key-change-me")

    # Строка подключения к базе данных SQLite.
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.join(BASE_DIR, "comics.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Папка для загружаемых обложек.
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "covers")

    # Количество комиксов на одной странице каталога.
    ITEMS_PER_PAGE = 8
