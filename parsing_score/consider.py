import pandas as pd
from transformers import pipeline
import torch

# === Настройки ===
PROSCORED_FILE = "scoring_result.xlsx"
RAW_FILE = "Untitled spreadsheet.xlsx"
OUTPUT_FILE = "updated_proscored_list.xlsx"
# Выбираем модель, которая поддерживает генерацию текста
MODEL_NAME = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"  # Маленькая, быстрая, подходит для промтов

# Загружаем модель
generator = pipeline(
    "text-generation",
    model=MODEL_NAME,
    torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
    device_map="auto"  # автоматически использует GPU, если доступен
)


def are_companies_same_llm(name1, name2):
    prompt = f"""
Сравни названия двух организаций. Совпадают ли они по смыслу? Ответь кратко: "да" или "нет".

Примеры:
- Valve Corporation и Valve → да
- Apple Inc. и Apple → да
- Google и Alphabet Inc. → нет
- Tesla и Tesla Inc. → да

Теперь:
- {name1}
- {name2}

Ответ:
"""
    try:
        response = generator(
            prompt,
            max_new_tokens=10,
            temperature=0.01,
            pad_token_id=50256  # для DialoGPT; для других моделей может отличаться
        )
        result = response[0]['generated_text'][len(prompt):].strip().lower()
        return "да" in result
    except Exception as e:
        print(f"Ошибка при вызове модели: {e}")
        return False


def find_best_match_llm(proscored_name, raw_companies):
    """
    Находит лучшее совпадение для одного названия из проскоренного списка
    среди списка необработанных компаний с помощью LLM.
    """
    for raw_name in raw_companies:
        if are_companies_same_llm(proscored_name, raw_name):
            return raw_name
    return None


# === Основной процесс ===
if __name__ == "__main__":
    # Загружаем файлы. Указываем, что столбец A - это 0-й столбец (по умолчанию)
    proscored_df = pd.read_excel(PROSCORED_FILE, header=None)
    raw_df = pd.read_excel(RAW_FILE, header=None)

    # Названия компаний - в столбце A (индекс 0)
    proscored_names = proscored_df.iloc[:, 0].dropna().astype(str).tolist()
    raw_names = raw_df.iloc[:, 0].dropna().astype(str).tolist()

    print("Сопоставляем названия с помощью LLM...")
    name_mapping = {}
    for p_name in proscored_names:
        best_match = find_best_match_llm(p_name, raw_names)
        if best_match:
            name_mapping[p_name] = best_match

    # Заменяем названия в проскоренном DataFrame (столбец A) на названия из RAW
    updated_df = proscored_df.copy()
    updated_df.iloc[:, 0] = updated_df.iloc[:, 0].apply(
        lambda x: name_mapping.get(str(x), x) if str(x) in name_mapping else x
    )

    # Удаляем строки, которых нет в raw списке (т.е. название в столбце A не найдено в raw_names)
    mask = updated_df.iloc[:, 0].isin(raw_names)
    updated_df = updated_df[mask].reset_index(drop=True)

    # Находим названия из raw, которых нет в обновлённом проскоренном списке
    existing_raw_names_in_output = set(updated_df.iloc[:, 0].dropna().astype(str).tolist())
    new_raw_names = [name for name in raw_names if name not in existing_raw_names_in_output]

    # Создаём DataFrame для новых строк (новые компании из raw)
    if new_raw_names:
        # Определяем количество столбцов в updated_df, чтобы создать новые строки с нужным количеством NaN
        num_cols = updated_df.shape[1]
        new_rows_df = pd.DataFrame("", index=range(len(new_raw_names)), columns=updated_df.columns)
        new_rows_df.iloc[:, 0] = new_raw_names  # Заполняем столбец A новыми названиями

        # Объединяем
        updated_df = pd.concat([updated_df, new_rows_df], ignore_index=True)

    # === УДАЛЕНИЕ ДУБЛИКАТОВ ===
    # Удаляем строки, если название в столбце A уже встречалось ранее (оставляем первое вхождение)
    updated_df = updated_df.drop_duplicates(subset=[updated_df.columns[0]], keep='first')

    # Сохраняем результат
    updated_df.to_excel(OUTPUT_FILE, index=False, header=False)
    print(f"✅ Обновлённый файл сохранён: {OUTPUT_FILE}")