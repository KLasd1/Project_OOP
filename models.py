from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship
from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)

    # Связь: у одного пользователя может быть много фильмов
    movies = relationship("Movie", back_populates="owner")


class Movie(Base):
    __tablename__ = "movies"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)       # Название фильма
    genre = Column(String, nullable=False)       # Жанр
    rating = Column(Integer, nullable=False)     # Оценка от 1 до 10
    watch_date = Column(String, nullable=False)  # Дата в формате ГГГГ-ММ-ДД
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    owner = relationship("User", back_populates="movies")