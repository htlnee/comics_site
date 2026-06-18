"""
Модели данных приложения «КомиксГид».

Описывает физическую модель базы данных в терминах ORM SQLAlchemy:
пользователи, комиксы, жанры, оценки/отзывы, избранное и предпочтения.
"""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


# --- Ассоциативные таблицы для связей "многие-ко-многим" ---

# Связь комикса и его жанров.
comic_genres = db.Table(
    "comic_genres",
    db.Column("comic_id", db.Integer, db.ForeignKey("comic.id"), primary_key=True),
    db.Column("genre_id", db.Integer, db.ForeignKey("genre.id"), primary_key=True),
)

# Жанровые предпочтения пользователя (используются для подбора).
user_preferences = db.Table(
    "user_preferences",
    db.Column("user_id", db.Integer, db.ForeignKey("user.id"), primary_key=True),
    db.Column("genre_id", db.Integer, db.ForeignKey("genre.id"), primary_key=True),
)


class User(UserMixin, db.Model):
    """Зарегистрированный пользователь сайта."""

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    reviews = db.relationship("Review", backref="user", cascade="all, delete-orphan")
    favorites = db.relationship("Favorite", backref="user", cascade="all, delete-orphan")
    preferred_genres = db.relationship("Genre", secondary=user_preferences,
                                       backref="fans")

    def set_password(self, password):
        """Сохраняет хэш пароля (пароль в открытом виде не хранится)."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Проверяет введённый пароль по сохранённому хэшу."""
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.username}>"


class Genre(db.Model):
    """Жанр комикса (супергерои, фэнтези, ужасы и т.д.)."""

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True, nullable=False)

    def __repr__(self):
        return f"<Genre {self.name}>"


class Comic(db.Model):
    """Комикс — основная сущность каталога."""

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    author = db.Column(db.String(160))
    publisher = db.Column(db.String(120))
    year = db.Column(db.Integer)
    pages = db.Column(db.Integer)
    age_rating = db.Column(db.String(8))          # 0+, 6+, 12+, 16+, 18+
    status = db.Column(db.String(32))             # Завершён / Выходит
    description = db.Column(db.Text)
    cover = db.Column(db.String(160))             # имя файла обложки
    base_rating = db.Column(db.Float, default=0)  # редакционная оценка (0..10)

    genres = db.relationship("Genre", secondary=comic_genres, backref="comics")
    reviews = db.relationship("Review", backref="comic", cascade="all, delete-orphan")
    favorites = db.relationship("Favorite", backref="comic", cascade="all, delete-orphan")

    @property
    def user_rating(self):
        """Средняя пользовательская оценка по 10-балльной шкале."""
        if not self.reviews:
            return None
        return round(sum(r.value for r in self.reviews) / len(self.reviews), 1)

    @property
    def display_rating(self):
        """Итоговый рейтинг для отображения: пользовательский или редакционный."""
        return self.user_rating if self.user_rating is not None else self.base_rating

    @property
    def genre_names(self):
        return [g.name for g in self.genres]

    def __repr__(self):
        return f"<Comic {self.title}>"


class Review(db.Model):
    """Оценка и текстовый отзыв пользователя о комиксе."""

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    comic_id = db.Column(db.Integer, db.ForeignKey("comic.id"), nullable=False)
    value = db.Column(db.Integer, nullable=False)   # 1..10
    text = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Favorite(db.Model):
    """Запись о добавлении комикса в избранное пользователя."""

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    comic_id = db.Column(db.Integer, db.ForeignKey("comic.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
