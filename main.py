import hashlib
import json
import os
import pandas as pd
import requests
from fastapi import FastAPI, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from database import Base, engine, get_db
from models import Movie, User
from analytics import create_analytics_charts

Base.metadata.create_all(bind=engine)
os.makedirs("static", exist_ok=True)

app = FastAPI(title="Кино-дневник")
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

COLORS_FILE = "genre_colors.json"
DEFAULT_COLOR = "#6c757d"

DEFAULT_GENRE_COLORS = {
    "Драма": "#5c6bc0",
    "Комедия": "#ffa726",
    "Боевик": "#ef5350",
    "Приключения": "#26a69a",
    "Мелодрама": "#ec407a",
    "Музыка": "#ab47bc",
    "Ужасы": "#424242",
    "Триллер": "#8d6e63",
    "Фантастика": "#29b6f6",
    "Фэнтези": "#7e57c2",
    "Криминал": "#d84315",
    "Детектив": "#546e7a",
    "Мультфильм": "#66bb6a",
    "Документальный": "#78909c",
    "Семейный": "#9ccc65",
    "Исторический": "#a1887f",
    "Военный": "#6d4c41",
    "Вестерн": "#bc6c25",
    "Другое": "#6c757d",
}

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

_TMDB_CACHE: dict[str, tuple[str, str]] | None = None


def load_tmdb_genres() -> dict[str, tuple[str, str]]:
    global _TMDB_CACHE
    if _TMDB_CACHE is not None:
        return _TMDB_CACHE

    cache: dict[str, tuple[str, str]] = {}
    if os.path.exists("tmdb_5000_movies.csv"):
        try:
            df = pd.read_csv(
                "tmdb_5000_movies.csv",
                usecols=["title", "genres", "release_date"],
            )
            for _, row in df.iterrows():
                title = str(row["title"]).strip().lower() if pd.notna(row["title"]) else ""
                if not title or title in cache:
                    continue
                genres = json.loads(row["genres"]) if pd.notna(row["genres"]) else []
                if genres:
                    eng_genre = genres[0].get("name", "")
                    rus_genre = GENRE_TRANSLATIONS.get(eng_genre, eng_genre)
                    year = str(row["release_date"])[:4] if pd.notna(row["release_date"]) else ""
                    cache[title] = (rus_genre, year)
        except Exception:
            pass

    _TMDB_CACHE = cache
    return _TMDB_CACHE


def load_genre_colors() -> dict:
    colors = DEFAULT_GENRE_COLORS.copy()
    if os.path.exists(COLORS_FILE):
        try:
            with open(COLORS_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                colors.update(saved)
        except (json.JSONDecodeError, OSError):
            pass
    return colors


def save_genre_colors(colors: dict):
    with open(COLORS_FILE, "w", encoding="utf-8") as f:
        json.dump(colors, f, ensure_ascii=False, indent=2)


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def get_current_user(request: Request, db: Session) -> User | None:
    user_id = request.cookies.get("user_id")
    if not user_id or not user_id.isdigit():
        return None
    return db.query(User).filter(User.id == int(user_id)).first()


def find_movie_info_api(title: str) -> dict:
    title_clean = title.strip()
    cache = load_tmdb_genres()
    key = title_clean.lower()

    if key in cache:
        genre, year = cache[key]
        return {"title": title_clean, "genre": genre, "year": year, "found": True}

    for cached_title, (genre, year) in cache.items():
        if key in cached_title:
            return {"title": title_clean, "genre": genre, "year": year, "found": True}

    url = "https://itunes.apple.com/search"
    params = {"term": title_clean, "media": "movie", "entity": "movie", "limit": 3}

    try:
        response = requests.get(url, params=params, timeout=6)
        if response.status_code == 200:
            results = response.json().get("results", [])
            for item in results:
                genre = item.get("primaryGenreName")
                if genre:
                    return {
                        "title": item.get("trackName", title_clean),
                        "genre": GENRE_TRANSLATIONS.get(genre, genre),
                        "year": item.get("releaseDate", "")[:4],
                        "found": True,
                    }
    except requests.RequestException:
        pass

    return {"title": title_clean, "genre": "", "year": "", "found": False}


@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="register.html",
        context={"error": None, "user": None},
    )


@app.post("/register", response_class=HTMLResponse)
def register_user(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    username = username.strip()
    existing_user = db.query(User).filter(User.username == username).first()
    if existing_user:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={"error": "Такой логин уже занят.", "user": None},
        )

    new_user = User(username=username, password_hash=hash_password(password))
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    response = RedirectResponse(url="/", status_code=303)
    response.set_cookie(key="user_id", value=str(new_user.id), httponly=True)
    return response


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"error": None, "user": None},
    )


@app.post("/login", response_class=HTMLResponse)
def login_user(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.username == username.strip()).first()
    if not user or user.password_hash != hash_password(password):
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={"error": "Неверный логин или пароль.", "user": None},
        )

    response = RedirectResponse(url="/", status_code=303)
    response.set_cookie(key="user_id", value=str(user.id), httponly=True)
    return response


@app.get("/logout")
def logout_user():
    response = RedirectResponse(url="/login", status_code=303)
    response.delete_cookie(key="user_id")
    return response


@app.get("/", response_class=HTMLResponse)
def index(
    request: Request,
    search: str = "",
    sort: str = "newest_added",
    db: Session = Depends(get_db),
):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=303)

    query = db.query(Movie).filter(Movie.user_id == user.id)

    search = search.strip()
    if search:
        query = query.filter(Movie.title.ilike(f"%{search}%"))

    if sort == "title_asc":
        query = query.order_by(Movie.title.asc())
    elif sort == "title_desc":
        query = query.order_by(Movie.title.desc())
    elif sort == "oldest_added":
        query = query.order_by(Movie.id.asc())
    elif sort == "watch_date":
        query = query.order_by(Movie.watch_date.desc(), Movie.id.desc())
    elif sort == "rating_desc":
        query = query.order_by(Movie.rating.desc(), Movie.id.desc())
    else:
        sort = "newest_added"
        query = query.order_by(Movie.id.desc())

    movies = query.all()

    all_user_movies = db.query(Movie).filter(Movie.user_id == user.id).all()
    genre_colors = load_genre_colors()
    genres = sorted({m.genre for m in all_user_movies})
    all_genres = sorted(set(genre_colors.keys()) | set(genres))

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "movies": movies,
            "user": user,
            "genres": genres,
            "all_genres": all_genres,
            "genre_colors": genre_colors,
            "default_color": DEFAULT_COLOR,
            "search": search,
            "sort": sort,
        },
    )


@app.get("/movie/{movie_id}", response_class=HTMLResponse)
def movie_card(request: Request, movie_id: int, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=303)

    movie = (
        db.query(Movie)
        .filter(Movie.id == movie_id, Movie.user_id == user.id)
        .first()
    )
    if not movie:
        return RedirectResponse(url="/", status_code=303)

    genre_colors = load_genre_colors()
    return templates.TemplateResponse(
        request=request,
        name="movie.html",
        context={
            "movie": movie,
            "user": user,
            "genre_colors": genre_colors,
            "default_color": DEFAULT_COLOR,
        },
    )


@app.post("/genres/colors")
async def update_genre_colors(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=303)

    form = await request.form()
    colors = load_genre_colors()
    for key, value in form.items():
        if key.startswith("color_"):
            genre_name = key[len("color_"):]
            colors[genre_name] = value

    save_genre_colors(colors)
    return RedirectResponse(url="/", status_code=303)


@app.post("/add")
def add_movie(
    request: Request,
    title: str = Form(...),
    genre: str = Form(...),
    rating: int = Form(...),
    watch_date: str = Form(...),
    db: Session = Depends(get_db),
):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=303)

    rating = max(1, min(10, rating))

    new_movie = Movie(
        title=title.strip(),
        genre=genre.strip(),
        rating=rating,
        watch_date=watch_date,
        user_id=user.id,
    )
    db.add(new_movie)
    db.commit()
    return RedirectResponse(url="/", status_code=303)


@app.post("/delete/{movie_id}")
def delete_movie(request: Request, movie_id: int, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=303)

    movie = (
        db.query(Movie)
        .filter(Movie.id == movie_id, Movie.user_id == user.id)
        .first()
    )
    if movie:
        db.delete(movie)
        db.commit()
    return RedirectResponse(url="/", status_code=303)


@app.get("/api/search")
def search_movie(title: str):
    return find_movie_info_api(title)


@app.get("/analytics", response_class=HTMLResponse)
def analytics(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse(url="/login", status_code=303)

    movies = db.query(Movie).filter(Movie.user_id == user.id).all()
    stats = create_analytics_charts(movies, output_path="static/charts.png")
    return templates.TemplateResponse(
        request=request,
        name="analytics.html",
        context={"stats": stats, "user": user},
    )