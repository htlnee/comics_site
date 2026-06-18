"""
КомиксГид — веб-сайт для подбора развлекательного контента (комиксов).

Главный модуль приложения: инициализация Flask, регистрация маршрутов
(каталог, страница комикса, подбор, авторизация, избранное, админ-панель).

Запуск:  python app.py
По умолчанию сайт доступен на http://127.0.0.1:5000
"""
from functools import wraps

from flask import (Flask, render_template, request, redirect, url_for,
                   flash, abort)
from flask_login import (LoginManager, login_user, logout_user,
                         login_required, current_user)

from config import Config
from models import db, User, Genre, Comic, Review, Favorite
from recommend import recommend, _age_value


def create_app():
    """Фабрика приложения: создаёт и настраивает экземпляр Flask."""
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)

    login_manager = LoginManager(app)
    login_manager.login_view = "login"
    login_manager.login_message = "Пожалуйста, войдите в систему."
    login_manager.login_message_category = "warning"

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    register_routes(app)

    # Делает список жанров доступным во всех шаблонах (для меню фильтров).
    @app.context_processor
    def inject_genres():
        return {"all_genres": Genre.query.order_by(Genre.name).all()}

    return app


def admin_required(view):
    """Декоратор: доступ к разделу только для администратора."""
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)
    return wrapper


def register_routes(app):
    # ---------------------- Главная страница ----------------------
    @app.route("/")
    def index():
        # Топ по рейтингу и недавно добавленные комиксы.
        top = sorted(Comic.query.all(),
                     key=lambda c: c.display_rating or 0, reverse=True)[:4]
        newest = Comic.query.order_by(Comic.id.desc()).limit(4).all()
        return render_template("index.html", top=top, newest=newest)

    # ------------------------- Каталог ---------------------------
    @app.route("/catalog")
    def catalog():
        q = request.args.get("q", "", type=str).strip()
        genre_id = request.args.get("genre", type=int)
        age = request.args.get("age", type=str)
        sort = request.args.get("sort", "rating", type=str)
        page = request.args.get("page", 1, type=int)

        query = Comic.query
        if q:
            like = f"%{q}%"
            query = query.filter(db.or_(Comic.title.ilike(like),
                                        Comic.author.ilike(like)))
        if genre_id:
            query = query.filter(Comic.genres.any(Genre.id == genre_id))
        if age:
            query = query.filter(Comic.age_rating == age)

        comics = query.all()

        # Сортировка (рейтинг вычисляется на стороне Python).
        if sort == "year":
            comics.sort(key=lambda c: c.year or 0, reverse=True)
        elif sort == "title":
            comics.sort(key=lambda c: c.title.lower())
        else:  # по рейтингу
            comics.sort(key=lambda c: c.display_rating or 0, reverse=True)

        # Простая постраничная навигация.
        per_page = app.config["ITEMS_PER_PAGE"]
        total = len(comics)
        pages = max(1, (total + per_page - 1) // per_page)
        page = min(max(1, page), pages)
        start = (page - 1) * per_page
        comics_page = comics[start:start + per_page]

        return render_template("catalog.html", comics=comics_page, q=q,
                               genre_id=genre_id, age=age, sort=sort,
                               page=page, pages=pages, total=total)

    # --------------------- Страница комикса ----------------------
    @app.route("/comic/<int:comic_id>")
    def comic_detail(comic_id):
        comic = db.session.get(Comic, comic_id) or abort(404)
        in_favorites = False
        user_review = None
        if current_user.is_authenticated:
            in_favorites = Favorite.query.filter_by(
                user_id=current_user.id, comic_id=comic.id).first() is not None
            user_review = Review.query.filter_by(
                user_id=current_user.id, comic_id=comic.id).first()
        # Похожие комиксы — по совпадению жанров.
        genre_ids = [g.id for g in comic.genres]
        similar = [c for (c, _s) in recommend(genre_ids, exclude_ids=[comic.id],
                                              limit=4)]
        return render_template("comic.html", comic=comic,
                               in_favorites=in_favorites,
                               user_review=user_review, similar=similar)

    # ----------------------- Отзыв/оценка ------------------------
    @app.route("/comic/<int:comic_id>/review", methods=["POST"])
    @login_required
    def add_review(comic_id):
        comic = db.session.get(Comic, comic_id) or abort(404)
        try:
            value = int(request.form.get("value", 0))
        except ValueError:
            value = 0
        text = request.form.get("text", "").strip()
        if not (1 <= value <= 10):
            flash("Оценка должна быть от 1 до 10.", "danger")
            return redirect(url_for("comic_detail", comic_id=comic.id))

        review = Review.query.filter_by(user_id=current_user.id,
                                        comic_id=comic.id).first()
        if review:
            review.value = value
            review.text = text
            flash("Ваш отзыв обновлён.", "success")
        else:
            db.session.add(Review(user_id=current_user.id, comic_id=comic.id,
                                  value=value, text=text))
            flash("Спасибо за отзыв!", "success")
        db.session.commit()
        return redirect(url_for("comic_detail", comic_id=comic.id))

    # ------------------------ Избранное --------------------------
    @app.route("/comic/<int:comic_id>/favorite", methods=["POST"])
    @login_required
    def toggle_favorite(comic_id):
        comic = db.session.get(Comic, comic_id) or abort(404)
        fav = Favorite.query.filter_by(user_id=current_user.id,
                                       comic_id=comic.id).first()
        if fav:
            db.session.delete(fav)
            flash("Удалено из избранного.", "info")
        else:
            db.session.add(Favorite(user_id=current_user.id, comic_id=comic.id))
            flash("Добавлено в избранное.", "success")
        db.session.commit()
        next_url = request.form.get("next") or url_for("comic_detail",
                                                       comic_id=comic.id)
        return redirect(next_url)

    @app.route("/favorites")
    @login_required
    def favorites():
        favs = Favorite.query.filter_by(user_id=current_user.id).all()
        comics = [f.comic for f in favs]
        return render_template("favorites.html", comics=comics)

    # ----------------- Подбор (рекомендации) ---------------------
    @app.route("/recommend", methods=["GET", "POST"])
    def recommend_view():
        if request.method == "POST":
            genre_ids = request.form.getlist("genres", type=int)
            try:
                min_rating = float(request.form.get("min_rating", 0))
            except ValueError:
                min_rating = 0.0
            age_choice = request.form.get("age_limit", "")
            age_limit = _age_value(age_choice) if age_choice else None

            exclude = []
            if current_user.is_authenticated:
                # Не предлагаем уже добавленное в избранное.
                exclude = [f.comic_id for f in
                           Favorite.query.filter_by(user_id=current_user.id)]

            results = recommend(genre_ids, min_rating=min_rating,
                                age_limit=age_limit, exclude_ids=exclude,
                                limit=12)
            return render_template("recommend_results.html", results=results,
                                   chosen=genre_ids)
        return render_template("recommend.html")

    # ----------------------- Регистрация -------------------------
    @app.route("/register", methods=["GET", "POST"])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for("index"))
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            password2 = request.form.get("password2", "")

            error = None
            if not username or not email or not password:
                error = "Заполните все поля."
            elif password != password2:
                error = "Пароли не совпадают."
            elif len(password) < 4:
                error = "Пароль должен быть не короче 4 символов."
            elif User.query.filter_by(username=username).first():
                error = "Такое имя пользователя уже занято."
            elif User.query.filter_by(email=email).first():
                error = "Этот e-mail уже зарегистрирован."

            if error:
                flash(error, "danger")
            else:
                user = User(username=username, email=email)
                user.set_password(password)
                db.session.add(user)
                db.session.commit()
                login_user(user)
                flash("Регистрация прошла успешно!", "success")
                return redirect(url_for("index"))
        return render_template("register.html")

    # -------------------------- Вход -----------------------------
    @app.route("/login", methods=["GET", "POST"])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for("index"))
        if request.method == "POST":
            login_field = request.form.get("login", "").strip()
            password = request.form.get("password", "")
            user = (User.query.filter_by(username=login_field).first()
                    or User.query.filter_by(email=login_field.lower()).first())
            if user and user.check_password(password):
                login_user(user)
                flash("Вы вошли в систему.", "success")
                next_url = request.args.get("next")
                return redirect(next_url or url_for("index"))
            flash("Неверное имя пользователя или пароль.", "danger")
        return render_template("login.html")

    @app.route("/logout")
    @login_required
    def logout():
        logout_user()
        flash("Вы вышли из системы.", "info")
        return redirect(url_for("index"))

    # ------------------------- Профиль ---------------------------
    @app.route("/profile", methods=["GET", "POST"])
    @login_required
    def profile():
        if request.method == "POST":
            genre_ids = request.form.getlist("genres", type=int)
            current_user.preferred_genres = Genre.query.filter(
                Genre.id.in_(genre_ids)).all()
            db.session.commit()
            flash("Предпочтения сохранены.", "success")
            return redirect(url_for("profile"))
        my_reviews = Review.query.filter_by(user_id=current_user.id).all()
        fav_count = Favorite.query.filter_by(user_id=current_user.id).count()
        pref_ids = [g.id for g in current_user.preferred_genres]
        return render_template("profile.html", my_reviews=my_reviews,
                               fav_count=fav_count, pref_ids=pref_ids)

    # ---------------------- Админ-панель -------------------------
    @app.route("/admin")
    @admin_required
    def admin_dashboard():
        comics = Comic.query.order_by(Comic.title).all()
        stats = {
            "comics": Comic.query.count(),
            "users": User.query.count(),
            "reviews": Review.query.count(),
            "genres": Genre.query.count(),
        }
        return render_template("admin/dashboard.html", comics=comics, stats=stats)

    @app.route("/admin/comic/new", methods=["GET", "POST"])
    @admin_required
    def admin_comic_new():
        if request.method == "POST":
            comic = _save_comic_from_form(Comic())
            db.session.add(comic)
            db.session.commit()
            flash("Комикс добавлен.", "success")
            return redirect(url_for("admin_dashboard"))
        return render_template("admin/comic_form.html", comic=None)

    @app.route("/admin/comic/<int:comic_id>/edit", methods=["GET", "POST"])
    @admin_required
    def admin_comic_edit(comic_id):
        comic = db.session.get(Comic, comic_id) or abort(404)
        if request.method == "POST":
            _save_comic_from_form(comic)
            db.session.commit()
            flash("Изменения сохранены.", "success")
            return redirect(url_for("admin_dashboard"))
        return render_template("admin/comic_form.html", comic=comic)

    @app.route("/admin/comic/<int:comic_id>/delete", methods=["POST"])
    @admin_required
    def admin_comic_delete(comic_id):
        comic = db.session.get(Comic, comic_id) or abort(404)
        db.session.delete(comic)
        db.session.commit()
        flash("Комикс удалён.", "info")
        return redirect(url_for("admin_dashboard"))

    def _save_comic_from_form(comic):
        """Заполняет объект комикса данными из формы администратора."""
        comic.title = request.form.get("title", "").strip()
        comic.author = request.form.get("author", "").strip()
        comic.publisher = request.form.get("publisher", "").strip()
        comic.year = request.form.get("year", type=int)
        comic.pages = request.form.get("pages", type=int)
        comic.age_rating = request.form.get("age_rating", "")
        comic.status = request.form.get("status", "")
        comic.description = request.form.get("description", "").strip()
        comic.cover = request.form.get("cover", "").strip() or "default.svg"
        try:
            comic.base_rating = float(request.form.get("base_rating", 0))
        except ValueError:
            comic.base_rating = 0
        genre_ids = request.form.getlist("genres", type=int)
        comic.genres = Genre.query.filter(Genre.id.in_(genre_ids)).all()
        return comic

    # ----------------------- Обработчики ошибок ------------------
    @app.errorhandler(403)
    def forbidden(_e):
        return render_template("error.html", code=403,
                               message="Доступ запрещён."), 403

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", code=404,
                               message="Страница не найдена."), 404


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
