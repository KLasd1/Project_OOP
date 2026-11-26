import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

credits = pd.read_csv('tmdb_5000_credits.csv')
history = pd.read_csv('user_history.csv')
df = history.merge(credits, on='movie_id', how='left')

def get_main_actor(text):
    cast = json.loads(text)
    return cast[0]['name'] if cast else None

def get_director(text):
    for person in json.loads(text):
        if person['job'] == 'Director':
            return person['name']
    return None

df['main_actor'] = df['cast'].apply(get_main_actor)
df['director'] = df['crew'].apply(get_director)

df['watch_date'] = pd.to_datetime(df['watch_date'])
df['month'] = df['watch_date'].dt.strftime('%Y-%m')

ratings = df['user_rating'].to_numpy()
mean_rating = ratings.mean()
median_rating = np.median(ratings)

rating_counts = df['user_rating'].value_counts().sort_index()
monthly_counts = df['month'].value_counts().sort_index()
top_actors = df['main_actor'].dropna().value_counts().head(5)

low = (df['user_rating'] <= 4).sum()
mid = df['user_rating'].between(5, 7).sum()
high = (df['user_rating'] >= 8).sum()

fig, axes = plt.subplots(2, 2, figsize=(13, 9))

axes[0, 0].bar(rating_counts.index, rating_counts.values, color='skyblue', edgecolor='black')
axes[0, 0].set_title('Распределение оценок пользователя')
axes[0, 0].set_xlabel('Оценка (от 1 до 10)')
axes[0, 0].set_ylabel('Количество фильмов')
axes[0, 0].set_xticks(range(1, 11))
axes[0, 0].grid(axis='y', linestyle='--', alpha=0.6)

axes[0, 1].plot(monthly_counts.index, monthly_counts.values, marker='o', color='green', linewidth=2)
axes[0, 1].set_title('Количество просмотренных фильмов по месяцам')
axes[0, 1].set_xlabel('Месяц')
axes[0, 1].set_ylabel('Количество фильмов')
axes[0, 1].grid(True, linestyle='--', alpha=0.6)

axes[1, 0].barh(top_actors.index[::-1], top_actors.values[::-1], color='coral', edgecolor='black')
axes[1, 0].set_title('Топ-5 актеров в главных ролях')
axes[1, 0].set_xlabel('Количество фильмов')
axes[1, 0].set_ylabel('Актер')
axes[1, 0].grid(axis='x', linestyle='--', alpha=0.6)

sizes = [high, mid, low]
labels = ['Высокие (8-10)', 'Средние (5-7)', 'Низкие (1-4)']
colors = ['#66b3ff', '#99ff99', '#ff9999']
axes[1, 1].pie(sizes, labels=labels, autopct='%1.1f%%', startangle=90, colors=colors)
axes[1, 1].set_title('Соотношение оценок по категориям')

plt.tight_layout()
plt.show()
