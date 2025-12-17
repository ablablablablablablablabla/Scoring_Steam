import re
import openpyxl
from openpyxl import Workbook
from tavily import TavilyClient
import atexit
import sys

# === НАСТРОЙКИ ===
OUTPUT_FILE = "games_publishers_enriched.xlsx"
INPUT_FILE = "publishers_analysis.xlsx"
API_KEY = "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"

tavily = TavilyClient(api_key=API_KEY)

# Загружаем исходный файл
input_wb = openpyxl.load_workbook(INPUT_FILE)
input_ws = input_wb.active

# Создаём новый файл и копируем данные
output_wb = Workbook()
output_ws = output_wb.active
for row in input_ws.iter_rows():
    output_ws.append([cell.value for cell in row])

# Добавляем заголовки для новых столбцов
max_col = output_ws.max_column
revenue_col = max_col + 1
linkedin_col = max_col + 2
output_ws.cell(row=1, column=revenue_col, value="Revenue")
output_ws.cell(row=1, column=linkedin_col, value="LinkedIn")

# Регистрируем автосохранение при завершении (даже при ошибке)
def save_on_exit():
    output_wb.save(OUTPUT_FILE)
    print(f"\n⚠️ Сохранено текущее состояние в '{OUTPUT_FILE}' из-за прерывания или ошибки.")

atexit.register(save_on_exit)

def extract_latest_annual_revenue(publisher_name):
    query = f'"{publisher_name}" ("annual revenue" OR "revenue" OR "financial results") (2023 OR 2024)'
    try:
        response = tavily.search(
            query=query,
            search_depth="advanced",
            include_answer=False,
            max_results=10
        )

        best_revenue = None
        best_year = 0

        for result in response.get("results", []):
            url = result.get("url", "").lower()
            if any(bad in url for bad in ["glassdoor", "indeed", "reddit", "quora", "youtube", "linkedin.com"]):
                continue

            content = result.get("content", "")
            matches = re.finditer(
                r'(\$?\s*(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s*(billion|million))',
                content,
                re.IGNORECASE
            )

            for match in matches:
                raw_num = match.group(2).replace(',', '')
                unit = match.group(3).lower()
                try:
                    num = float(raw_num)
                    revenue_in_millions = int(num * 1000) if unit.startswith('b') else int(num)
                except ValueError:
                    continue

                start, end = match.span()
                snippet = content[max(0, start - 100):end + 100]
                year_match = re.search(r'\b(2023|2024)\b', snippet)
                if year_match:
                    year = int(year_match.group(1))
                    if year > best_year or (year == best_year and revenue_in_millions > (best_revenue or 0)):
                        best_year = year
                        best_revenue = revenue_in_millions

        return best_revenue
    except Exception as e:
        print(f"⚠️ Ошибка при поиске выручки для {publisher_name}: {e}")
        return None

def check_linkedin_exists(company_name):
    try:
        response = tavily.search(
            query=f"{company_name} linkedin",
            search_depth="basic",
            max_results=5
        )
        for result in response.get("results", []):
            url = result.get("url", "").lower()
            if "linkedin.com/company/" in url:
                return True
        return False
    except Exception as e:
        print(f"⚠️ Ошибка при проверке LinkedIn для {company_name}: {e}")
        return False

# Обработка строк
start_row = 2
for row_idx in range(start_row, output_ws.max_row + 1):
    publisher = output_ws.cell(row=row_idx, column=1).value
    if not publisher or not isinstance(publisher, str):
        output_ws.cell(row=row_idx, column=revenue_col, value="0")
        output_ws.cell(row=row_idx, column=linkedin_col, value=0)
        output_wb.save(OUTPUT_FILE)  # Сохраняем сразу
        continue

    print(f"Обрабатываю: {publisher}")

    # Выручка
    revenue = extract_latest_annual_revenue(publisher)
    output_ws.cell(row=row_idx, column=revenue_col, value=revenue if revenue is not None else "0")

    # LinkedIn
    has_linkedin = check_linkedin_exists(publisher)
    output_ws.cell(row=row_idx, column=linkedin_col, value=1 if has_linkedin else 0)

    print(f" → Выручка: {revenue} млн $ | LinkedIn: {1 if has_linkedin else 0}")

    # Сохраняем после каждой строки
    output_wb.save(OUTPUT_FILE)

print(f"\n✅ Готово! Результаты сохранены в '{OUTPUT_FILE}'")
# Отменяем автосохранение, так как всё прошло успешно
atexit.unregister(save_on_exit)