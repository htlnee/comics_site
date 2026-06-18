"""
Модуль подбора (рекомендаций) комиксов.

Реализует контентную (content-based) модель рекомендаций: комиксы
ранжируются по совпадению жанров с предпочтениями пользователя и по
их рейтингу. Это ядро функции «подбор развлекательного контента».
"""
from models import Comic


def score_comic(comic, preferred_genre_ids, min_rating=0.0, age_limit=None):
    """
    Вычисляет оценку соответствия комикса предпочтениям пользователя.

    Итоговая оценка складывается из двух компонентов:
      * жанровое совпадение (доля совпавших жанров) — вес 0.7;
      * нормированный рейтинг комикса (rating / 10) — вес 0.3.

    Возвращает число в диапазоне [0, 1] либо None, если комикс
    отсеян по жёстким фильтрам (рейтинг/возраст).
    """
    rating = comic.display_rating or 0

    # Жёсткий фильтр по минимальному рейтингу.
    if rating < min_rating:
        return None

    # Жёсткий фильтр по возрастному ограничению (если задан).
    if age_limit is not None and _age_value(comic.age_rating) > age_limit:
        return None

    comic_genre_ids = {g.id for g in comic.genres}

    if preferred_genre_ids:
        matched = comic_genre_ids & set(preferred_genre_ids)
        genre_score = len(matched) / len(preferred_genre_ids)
    else:
        # Если предпочтения не заданы, опираемся только на рейтинг.
        genre_score = 0.0

    rating_score = rating / 10.0
    return round(0.7 * genre_score + 0.3 * rating_score, 4)


def recommend(preferred_genre_ids, min_rating=0.0, age_limit=None,
              exclude_ids=None, limit=12):
    """
    Возвращает список комиксов, наиболее соответствующих предпочтениям.

    :param preferred_genre_ids: список id выбранных жанров;
    :param min_rating: минимальный допустимый рейтинг;
    :param age_limit: верхняя граница возрастного рейтинга (число);
    :param exclude_ids: id комиксов, которые нужно исключить;
    :param limit: максимальное число результатов.
    :return: список кортежей (comic, score), отсортированный по убыванию.
    """
    exclude_ids = set(exclude_ids or [])
    results = []

    for comic in Comic.query.all():
        if comic.id in exclude_ids:
            continue
        s = score_comic(comic, preferred_genre_ids, min_rating, age_limit)
        if s is None:
            continue
        results.append((comic, s))

    # Сортировка: сначала по соответствию, при равенстве — по рейтингу.
    results.sort(key=lambda pair: (pair[1], pair[0].display_rating or 0),
                 reverse=True)
    return results[:limit]


def _age_value(age_rating):
    """Преобразует строковый возрастной рейтинг ('16+') в число (16)."""
    if not age_rating:
        return 0
    digits = "".join(ch for ch in age_rating if ch.isdigit())
    return int(digits) if digits else 0
