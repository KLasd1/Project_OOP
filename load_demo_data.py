import hashlib
import json
import pandas as pd
from database import Base, SessionLocal, engine
from models import Movie, User

Base.metadata.create_all(bind=engine)

GENRE_TRANSLATIONS = {
    "Action": "Боевик",
    "Adventure": "Приключения",
    "Animation": "Мультфильм",
    "Comedy": "Комедия",
    "Crime": "Криминал",
    "Documentary": "Документальный",
    "Drama": "Драма",
    "Family": "Семейный",
    "Fantasy": "Фэнтези",
    "History": "Исторический",
    "Horror": "Ужасы",
    "Music": "Музыка",
    "Mystery": "Детектив",
    "Romance": "Мелодрама",
    "Science Fiction": "Фантастика",
    "Sci-Fi": "Фантастика",
    "Thriller": "Триллер",
    "War": "Военный",
    "Western": "Вестерн",
}


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def extract_first_genre(genres_str: str) -> str:
    """Достаёт название первого жанра из JSON-строки и переводит на русский."""
    try:
        genres = json.loads(genres_str)
        if genres:
            eng_name = genres[0].get("name", "Другое")
            return GENRE_TRANSLATIONS.get(eng_name, eng_name)
    except (json.JSONDecodeError, TypeError):
        pass
    return "Другое"


def load_demo_user():
    db = SessionLocal()
    try:
        demo_user = db.query(User).filter(User.username == "demo").first()
        if not demo_user:
            demo_user = User(username="demo", password_hash=hash_password("123456"))
            db.add(demo_user)
            db.commit()
            db.refresh(demo_user)
            print("Создан пользователь: demo (пароль: 123456)")

        db.query(Movie).filter(Movie.user_id == demo_user.id).delete()
        db.commit()

        history = pd.read_csv("user_history.csv")
        movies_df = pd.read_csv("tmdb_5000_movies.csv")[["id", "title", "genres"]]
        movies_df = movies_df.rename(columns={"id": "movie_id"})
        df = history.merge(movies_df, on="movie_id", how="left")

        movies_to_add = []
        for _, row in df.iterrows():
            title = str(row["title"]) if pd.notna(row["title"]) else f"Фильм #{row['movie_id']}"
            genre = extract_first_genre(row["genres"]) if pd.notna(row["genres"]) else "Другое"
            rating = int(row["user_rating"])
            watch_date = str(row["watch_date"])

            movies_to_add.append(
                Movie(
                    title=title,
                    genre=genre,
                    rating=rating,
                    watch_date=watch_date,
                    user_id=demo_user.id,
                )
            )

        db.add_all(movies_to_add)
        db.commit()
        print(f"Готово! Загружено {len(movies_to_add)} фильмов с русскими жанрами.")
    finally:
        db.close()


if __name__ == "__main__":
    load_demo_user()