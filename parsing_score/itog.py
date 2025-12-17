import pandas as pd
import numpy as np

# Путь к файлу
file_path = "games_publishers_enriched.xlsx"
df = pd.read_excel(file_path)

# Обработка пропусков
df = df.fillna({
    'avg_rating': 0,
    'released_rated_games': 0,
    'upcoming_games': 0,
    'Revenue': np.nan,
    'LinkedIn': ''
})

# --- Расчёт баллов (функции те же) ---

def score_rating(rating):
    if rating >= 4:
        return 3
    elif 3 <= rating < 4:
        return 2
    else:
        return 1

# 2) Выручка (Revenue)
def score_revenue(rev):
    if pd.isna(rev) or rev == '' or str(rev).lower() in ['не найдено', '-', 'none', 'н/д']:
        return 0
    try:
        rev = float(rev)
    except (ValueError, TypeError):
        return 0
    if rev == 0:
        return 1
    elif rev < 0.1:
        return 1
    elif 0.1 <= rev < 1:
        return 2
    elif 1 <= rev < 5:
        return 3
    elif rev >= 50:
        return 4
    else:
        # от 5 млн до 50 млн — не указано в ТЗ → предположим, даём 3 (макс до 50М)
        return 3

def score_games_count(games):
    if pd.isna(games):
        games = 0
    try:
        games = int(games)
    except (ValueError, TypeError):
        games = 0
    if games >= 300:
        return 3
    elif 200 <= games < 300:
        return 2
    elif 30 <= games < 200:
        return 1
    else:
        return 0

def score_linkedin(link):
    return 1 if pd.notna(link) and str(link).strip() not in ['', 'нет', 'no', '-', 'None'] else 0

# --- Вычисляем скоринги ---
df['Score_Games_Count'] = df['released_rated_games'].apply(score_games_count)
df['Score_Rating'] = df['avg_rating'].apply(score_rating)
df['Score_Upcoming'] = df['upcoming_games'].apply(lambda x: int(x) if pd.notna(x) and str(x).isdigit() else 0)
df['Score_Revenue'] = df['Revenue'].apply(score_revenue)
df['Score_LinkedIn'] = df['LinkedIn'].apply(score_linkedin)

# --- Формируем итоговый порядок столбцов ---
original_cols = ['publisher', 'released_rated_games', 'avg_rating', 'upcoming_games', 'Revenue', 'LinkedIn']

# Пустой столбец как отступ (можно назвать " " чтобы Excel не скрывал)
df[' '] = ''  # ← это будет пустой столбец

# Новые столбцы в нужном порядке
new_score_cols = ['Score_Games_Count', 'Score_Rating', 'Score_Upcoming', 'Score_Revenue', 'Score_LinkedIn']

# Итоговый порядок: оригинальные + отступ + новые столбцы скоринга
final_cols = original_cols + [' '] + new_score_cols

# Считаем Total_Score (уже после добавления всех скорингов)
# ... (всё до строки с расчётом Total_Score остаётся без изменений)

# Считаем Total_Score как сумму всех компонентов
df['Total_Score'] = (
    df['Score_Games_Count'] +
    df['Score_Rating'] +
    df['Score_Upcoming'] +
    df['Score_Revenue'] +
    df['Score_LinkedIn']
)

# Применяем ограничение: если released_rated_games < 10 → Total_Score ≤ 2
df['Total_Score'] = df.apply(
    lambda row: min(row['Total_Score'], 2) if row['released_rated_games'] < 10 else row['Total_Score'],
    axis=1
)

# Добавляем Total_Score в конец
final_cols.append('Total_Score')

# Пересобираем DataFrame в нужном порядке
df = df[final_cols]

# Сохраняем
output_path = "scoring_result.xlsx"
df.to_excel(output_path, index=False)

print(f"✅ Скоринг завершён! Столбцы добавлены после LinkedIn с отступом.")
print(f"📁 Результат: {output_path}")