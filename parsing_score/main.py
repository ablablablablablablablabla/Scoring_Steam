import requests
from datetime import date
import time
import pandas as pd
import sys

# === НАСТРОЙКА ===
API_KEY = "1f52e4e93d544b2583c733e44ce952e2"  # ←←← ЗАМЕНИ!
OUTPUT_FILE = "publishers_analysis.xlsx"
SAVE_EVERY = 5
MAX_RETRIES = 5


def safe_save(df, filename):
    try:
        df.to_excel(filename, index=False)
        print(f"\n💾 Данные сохранены в: {filename}")
    except Exception as e:
        print(f"⚠️ Не удалось сохранить: {e}")


def fetch_with_retry(url, params, max_retries=MAX_RETRIES):
    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.get(url, params=params, timeout=10)
            if resp.status_code == 200:
                return resp.json()
            elif resp.status_code in (502, 503, 504):  # временные серверные ошибки
                print(f"🕒 Сервер временно недоступен ({resp.status_code}). Попытка {attempt}/{max_retries}...")
            else:
                # Любая другая ошибка — не повторяем
                raise Exception(f"HTTP {resp.status_code}: {resp.text[:200]}")
        except requests.RequestException as e:
            print(f"⚠️ Ошибка сети (попытка {attempt}/{max_retries}): {e}")

        if attempt < max_retries:
            wait = 2 ** (attempt - 1)  # экспоненциальная задержка: 1, 2, 4, 8, ...
            time.sleep(wait)
        else:
            raise Exception(f"Не удалось получить данные после {max_retries} попыток")


def get_publishers_page(page=1, page_size=20):
    url = "https://api.rawg.io/api/publishers"
    params = {
        "key": API_KEY,
        "page": page,
        "page_size": page_size,
        "ordering": "-games_count"
    }
    data = fetch_with_retry(url, params)
    return data


def get_all_games_for_publisher(publisher_id, date_from, date_to, max_pages=10):
    all_games = []
    for page in range(1, max_pages + 1):
        params = {
            "key": API_KEY,
            "publishers": publisher_id,
            "dates": f"{date_from},{date_to}",
            "page": page,
            "page_size": 50
        }
        try:
            data = fetch_with_retry("https://api.rawg.io/api/games", params)
            games = data.get("results", [])
            if not games:
                break
            all_games.extend(games)

        except Exception as e:
            print(f"⚠️ Пропуск страницы {page} для издателя {publisher_id}: {e}")
            break  # не пытаемся дальше — возможно, издатель не имеет игр в диапазоне
    return all_games


def analyze_publisher(pub):
    pub_id = pub["id"]
    pub_name = pub["name"]

    released = get_all_games_for_publisher(pub_id, "1970-01-01", "2025-11-04")
    released_with_rating = [g for g in released if g.get("rating", 0) > 0]
    avg_rating = (
        round(sum(g["rating"] for g in released_with_rating) / len(released_with_rating), 2)
        if released_with_rating else None
    )

    upcoming = get_all_games_for_publisher(pub_id, "2025-11-05", "2030-12-31")
    upcoming_count = len(upcoming)

    return {
        "publisher": pub_name,
        "released_rated_games": len(released_with_rating),
        "avg_rating": avg_rating,
        "upcoming_games": upcoming_count
    }


def main():
    print("🔍 Запуск анализа издателей с поддержкой повторных попыток...")
    results = []
    page = 128
    publisher_counter = 0

    try:
        while True:
            print(f"\n📄 Загрузка страницы издателей: {page}")
            try:
                data = get_publishers_page(page=page, page_size=20)
            except Exception as e:
                print(f"❌ Не удалось загрузить страницу {page} даже после повторных попыток: {e}")
                break

            publishers = data.get("results", [])
            if not publishers:
                print("✅ Издатели закончились.")
                break

            for pub in publishers:
                publisher_counter += 1
                print(f"[{publisher_counter}] {pub['name']}")
                try:
                    res = analyze_publisher(pub)
                    results.append(res)
                except Exception as e:
                    print(f"❌ Ошибка при анализе '{pub['name']}': {e}")
                    # не прерываем — сохраняем то, что есть

                if publisher_counter % SAVE_EVERY == 0:
                    safe_save(pd.DataFrame(results), OUTPUT_FILE)

            if not data.get("next"):
                print("🔚 Достигнут конец списка.")
                break
            page += 1

    except KeyboardInterrupt:
        print("\n🛑 Прервано пользователем.")
    except Exception as e:
        print(f"\n💥 КРИТИЧЕСКАЯ ОШИБКА: {e}")

    # Финальное сохранение
    if results:
        df = pd.DataFrame(results)
        safe_save(df, OUTPUT_FILE)
        print("\n" + "="*80)
        print("РЕЗУЛЬТАТ:")
        print("="*80)
        print(df.to_string(index=False, na_rep="-"))
    else:
        print("Нет данных для сохранения.")


if __name__ == "__main__":
    main()