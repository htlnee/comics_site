"""
Точка входа для продакшен-сервера (WSGI).

Запуск через Waitress (рекомендуется на Windows):
    waitress-serve --listen=0.0.0.0:8000 wsgi:app

Или просто запусти этот файл:
    python wsgi.py

Порт берётся из переменной окружения PORT (по умолчанию 8000).
"""
import os

from app import app  # app = create_app() уже создан в app.py

if __name__ == "__main__":
    from waitress import serve

    port = int(os.environ.get("PORT", 8000))
    host = os.environ.get("HOST", "0.0.0.0")
    print(f"Запуск продакшен-сервера на http://{host}:{port}")
    serve(app, host=host, port=port)
