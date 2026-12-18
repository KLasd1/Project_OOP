import os
import pandas as pd
import matplotlib
import matplotlib.pyplot as plt

# Нужно, чтобы matplotlib не пытался открыть окно на сервере
matplotlib.use("Agg")


def create_analytics_charts(movies: list, output_path: str = "static/charts.png") -> dict:
    """Строит графики по списку фильмов и возвращает общую статистику."""
    os.makedirs("static", exist_ok=True)

    if not movies:
        return {
            "total": 0,
            "avg_rating": 0,
            "favorite_genre": "Нет данных",
            "chart_ready": False,
        }

    # Переводим объекты из БД в DataFrame
    data = [
        {
            "title": m.title,
            "genre": m.genre,
            "rating": m.rating,
            "watch_date": m.watch_date,
        }
        for m in movies
    ]
    df = pd.DataFrame(data)
    df["month"] = df["watch_date"].str.slice(0, 7)  # Берем только ГГГГ-ММ

    # Считаем простую статистику
    total = len(df)
    avg_rating = round(df["rating"].mean(), 2)
    favorite_genre = df["genre"].value_counts().idxmax()

    # Создаем фигуру с 4 графиками (2x2)
    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    fig.suptitle("Аналитика моего кино-дневника", fontsize=16)

    # 1. Распределение оценок
    rating_counts = df["rating"].value_counts().sort_index()
    axes[0, 0].bar(rating_counts.index, rating_counts.values, color="skyblue", edgecolor="black")
    axes[0, 0].set_title("Распределение оценок")
    axes[0, 0].set_xlabel("Оценка (от 1 до 10)")
    axes[0, 0].set_ylabel("Количество фильмов")
    axes[0, 0].set_xticks(range(1, 11))
    axes[0, 0].grid(axis="y", linestyle="--", alpha=0.6)

    # 2. Количество фильмов по месяцам
    monthly_counts = df["month"].value_counts().sort_index()
    axes[0, 1].plot(monthly_counts.index, monthly_counts.values, marker="o", color="green", linewidth=2)
    axes[0, 1].set_title("Просмотрено фильмов по месяцам")
    axes[0, 1].set_xlabel("Месяц")
    axes[0, 1].set_ylabel("Количество фильмов")
    axes[0, 1].grid(True, linestyle="--", alpha=0.6)

    # 3. Топ жанров
    genre_counts = df["genre"].value_counts().head(5)
    axes[1, 0].barh(genre_counts.index, genre_counts.values, color="coral", edgecolor="black")
    axes[1, 0].invert_yaxis()
    axes[1, 0].set_title("Топ-5 любимых жанров")
    axes[1, 0].set_xlabel("Количество фильмов")
    axes[1, 0].grid(axis="x", linestyle="--", alpha=0.6)

    # 4. Соотношение оценок по категориям
    high = int((df["rating"] >= 8).sum())
    medium = int(((df["rating"] >= 5) & (df["rating"] <= 7)).sum())
    low = int((df["rating"] <= 4).sum())

    labels = []
    values = []
    colors = []
    for label, val, color in [
        ("Высокие (8-10)", high, "#66b3ff"),
        ("Средние (5-7)", medium, "#99ff99"),
        ("Низкие (1-4)", low, "#ff9999"),
    ]:
        if val > 0:
            labels.append(label)
            values.append(val)
            colors.append(color)

    axes[1, 1].pie(values, labels=labels, autopct="%1.1f%%", startangle=90, colors=colors)
    axes[1, 1].set_title("Соотношение оценок по категориям")

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig(output_path)
    plt.close(fig)

    return {
        "total": total,
        "avg_rating": avg_rating,
        "favorite_genre": favorite_genre,
        "chart_ready": True,
    }