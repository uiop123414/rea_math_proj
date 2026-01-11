"""
data_collection.py (ВЕРСИЯ С АКТУАЛЬНЫМИ ПЕРИОДАМИ)

Сравнение: начало эры LLM (2023) vs массовое внедрение (2024-2025)
"""

import requests
import time
import pandas as pd
from tqdm import tqdm
import sys
from datetime import datetime

# Ключевые слова для поиска
KEYWORDS = [
    "искусственный интеллект",
    "машинное обучение",
    "нейросети",
    "ChatGPT",
    "AI",
    "ML",
    "data scientist",
    "аналитик данных",
    "deep learning",
    "computer vision",
    "NLP",
    "prompt engineer",
    "LLM",
    "GPT"
]

# НОВЫЕ ПЕРИОДЫ - только то, что доступно в API
PERIODS = {
    "2023": {"start_year": 2023, "end_year": 2023, "label": "2023_early_llm"},
    "2024-2025": {"start_year": 2024, "end_year": 2025, "label": "2024_2025_mass_adoption"},
}

# hh.ru API endpoint
API_URL = "https://api.hh.ru/vacancies"

# Максимум вакансий на страницу
PER_PAGE = 100
REQUESTS_PER_SECOND = 3

# User-Agent для запросов
HEADERS = {
    'User-Agent': 'AI Jobs Research/1.0 (educational project)'
}

def get_vacancy_details(vacancy_id):
    """
    Получить детальную информацию о вакансии по ID
    """
    try:
        url = f"https://api.hh.ru/vacancies/{vacancy_id}"
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return None

def collect_vacancies(keyword, max_pages=20):
    '''
    Собрать вакансии с API с заданным ключевым словом.
    '''
    vacancies = []
    page = 0
    
    params = {
        "text": keyword,
        "per_page": PER_PAGE,
        "page": page,
        "area": 113,  # Россия
        "only_with_salary": False,
    }
    
    while True:
        params["page"] = page
        
        try:
            resp = requests.get(API_URL, params=params, headers=HEADERS, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            
            found = data.get('found', 0)
            items_count = len(data.get('items', []))
            
            if items_count == 0:
                break
            
            for item in data.get('items', []):
                # Собираем базовую информацию без детальных запросов (быстрее)
                vacancy = {
                    "id": item.get("id", ""),
                    "name": item.get("name", ""),
                    "salary_from": item["salary"]["from"] if item.get("salary") else None,
                    "salary_to": item["salary"]["to"] if item.get("salary") else None,
                    "salary_currency": item["salary"]["currency"] if item.get("salary") else None,
                    "skills": [],  # Заполним позже при необходимости
                    "experience": item["experience"]["name"] if item.get("experience") else None,
                    "area": item["area"]["name"] if item.get("area") else None,
                    "published_at": item.get("published_at", ""),
                    "description": item.get("snippet", {}).get("requirement", ""),
                    "employer": item["employer"]["name"] if item.get("employer") else None,
                    "employment": item["employment"]["name"] if item.get("employment") else None,
                    "schedule": item["schedule"]["name"] if item.get("schedule") else None,
                    "url": item.get("alternate_url", ""),
                    "keyword": keyword
                }
                vacancies.append(vacancy)
            
            page += 1
            
            if page >= data.get('pages', 1) or page >= max_pages:
                break
            
            time.sleep(1 / REQUESTS_PER_SECOND)
            
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 400:
                print(f"\n⚠️  Достигнут лимит страниц", file=sys.stderr)
            break
        except Exception as e:
            print(f"\n❌ Ошибка: {e}", file=sys.stderr)
            break
    
    return vacancies

def filter_by_date_range(df, start_year, end_year):
    """
    Фильтровать датафрейм по году публикации
    """
    df['published_at'] = pd.to_datetime(df['published_at'], errors='coerce')
    df['year'] = df['published_at'].dt.year
    
    filtered = df[(df['year'] >= start_year) & (df['year'] <= end_year)]
    return filtered

def main():
    print("\n" + "="*70)
    print("  СБОР ВАКАНСИЙ С HH.RU - ВЛИЯНИЕ LLM НА РЫНОК ТРУДА")
    print("  Периоды: 2023 (начало эры LLM) vs 2024-2025 (массовое внедрение)")
    print("="*70 + "\n")
    
    # Собираем все доступные вакансии
    print("📊 Сбор вакансий по всем ключевым словам...")
    all_vacancies = []
    
    for keyword in tqdm(KEYWORDS, desc='Общий прогресс'):
        vacancies = collect_vacancies(keyword, max_pages=20)
        all_vacancies.extend(vacancies)
        time.sleep(0.5)  # Дополнительная пауза между ключевыми словами
    
    print(f"\n✅ Всего собрано: {len(all_vacancies)} записей")
    
    # Создаем общий датафрейм
    df = pd.DataFrame(all_vacancies)
    
    if df.empty:
        print("\n❌ ОШИБКА: Не удалось собрать данные!")
        return
    
    # Удаляем дубликаты по ID
    df.drop_duplicates(subset=["id"], inplace=True)
    print(f"После удаления дубликатов: {len(df)} уникальных вакансий")
    
    # Разделяем по новым периодам
    df_2023 = filter_by_date_range(df.copy(), 2023, 2023)
    df_2024_2025 = filter_by_date_range(df.copy(), 2024, 2025)
    
    # Сохраняем
    filename_1 = "ai_jobs_2023.csv"
    filename_2 = "ai_jobs_2024_2025.csv"
    
    df_2023.to_csv(filename_1, index=False, encoding='utf-8-sig')
    df_2024_2025.to_csv(filename_2, index=False, encoding='utf-8-sig')
    
    print("\n" + "="*70)
    print("📁 РЕЗУЛЬТАТЫ СОХРАНЕНЫ:")
    print("="*70)
    print(f"  • {filename_1}: {len(df_2023)} вакансий")
    print(f"  • {filename_2}: {len(df_2024_2025)} вакансий")
    print(f"  • Всего уникальных: {len(df)}")
    print("="*70 + "\n")
    
    # Статистика по годам
    df['published_at'] = pd.to_datetime(df['published_at'], errors='coerce')
    df['year'] = df['published_at'].dt.year
    print("📊 Распределение по годам:")
    print(df['year'].value_counts().sort_index())
    print()
    
    # Сохраняем полный набор
    df.to_csv("ai_jobs_all.csv", index=False, encoding='utf-8-sig')
    print(f"💾 Полный набор сохранен: ai_jobs_all.csv\n")

if __name__ == "__main__":
    main()
