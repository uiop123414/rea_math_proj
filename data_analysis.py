"""
data_analysis.py (ОБНОВЛЕННАЯ ВЕРСИЯ)

Анализируем собранные вакансии: основные метрики, визуализации, экспорт.
Периоды: 2023 vs 2024-2025
+ Интеграция исторических данных 2019-2022
"""

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
import warnings
warnings.filterwarnings('ignore')

# Для совместимости графиков
import matplotlib
matplotlib.use('Agg')
plt.rcParams['font.family'] = 'DejaVu Sans'
plt.rcParams['axes.unicode_minus'] = False

import os

# ОБНОВЛЕННЫЕ ФАЙЛЫ
CSV_FILES = ["ai_jobs_2023.csv", "ai_jobs_2024_2025.csv"]

# Исторические данные 2019-2022 (из открытых источников)
HISTORICAL_DATA = {
    "2019-2022": {
        "count_estimate": 5000,  # Оценочное количество вакансий по ML/DS
        "median_salary": 150000,  # Медианная зарплата Data Scientist
        "mean_salary": 180000,
        "growth_rate": 40,  # % роста вакансий в год
        "top_skills": ["Python", "SQL", "Machine Learning", "Statistics", "Pandas", "scikit-learn", "TensorFlow", "Docker", "Git", "Linux"],
        "top_cities": ["Москва", "Санкт-Петербург", "Новосибирск", "Екатеринбург", "Казань"],
        "sources": [
            "hh.ru исследование 2019-2020",
            "MADE + hh.ru: рост вакансий в 30 раз за 2014-2024",
            "CNews: спрос на DS вырос в 2 раза за 2019-2020"
        ]
    }
}

def clean_salary(df):
    """Очистка и нормализация зарплат"""
    # Конвертируем все в рубли (если есть другие валюты)
    exchange_rates = {
        'RUR': 1,
        'RUB': 1,
        'USD': 95,  # Средний курс
        'EUR': 105,
        'KZT': 0.2
    }
    
    df['salary_currency'] = df['salary_currency'].fillna('RUR')
    df['exchange_rate'] = df['salary_currency'].map(exchange_rates).fillna(1)
    
    df['salary_from_rub'] = df['salary_from'] * df['exchange_rate']
    df['salary_to_rub'] = df['salary_to'] * df['exchange_rate']
    
    # Средняя зарплата
    df["salary_avg"] = df.apply(
        lambda row: np.mean([row["salary_from_rub"], row["salary_to_rub"]])
        if pd.notnull(row["salary_from_rub"]) and pd.notnull(row["salary_to_rub"])
        else row["salary_from_rub"] or row["salary_to_rub"], axis=1)
    
    # Фильтруем аномалии (зарплаты > 1М или < 20к подозрительны)
    df.loc[df['salary_avg'] > 1000000, 'salary_avg'] = np.nan
    df.loc[df['salary_avg'] < 20000, 'salary_avg'] = np.nan
    
    return df

def extract_skills_from_description(description):
    """Извлечение ключевых навыков из описания вакансии"""
    if pd.isna(description):
        return []
    
    description_lower = str(description).lower()
    
    # Расширенный список навыков для поиска
    skills_keywords = {
        'Python': ['python', 'пайтон'],
        'Machine Learning': ['machine learning', 'ml', 'машинное обучение', 'машинного обучения'],
        'Deep Learning': ['deep learning', 'глубокое обучение', 'нейронные сети'],
        'NLP': ['nlp', 'natural language processing', 'обработка текста', 'обработка языка'],
        'Computer Vision': ['computer vision', 'cv', 'компьютерное зрение', 'распознавание изображений'],
        'ChatGPT': ['chatgpt', 'chat gpt', 'чатгпт'],
        'LLM': ['llm', 'large language model', 'большие языковые модели'],
        'Prompt Engineering': ['prompt engineering', 'промпт', 'prompt'],
        'TensorFlow': ['tensorflow', 'тензорфлоу'],
        'PyTorch': ['pytorch', 'пайторч'],
        'SQL': ['sql', 'mysql', 'postgresql', 'база данных'],
        'Docker': ['docker', 'докер', 'контейнер'],
        'Git': ['git', 'github', 'gitlab'],
        'Pandas': ['pandas', 'пандас'],
        'NumPy': ['numpy', 'нумпай'],
        'scikit-learn': ['scikit', 'sklearn'],
        'Kubernetes': ['kubernetes', 'k8s'],
        'MLOps': ['mlops', 'ml ops'],
        'RAG': ['rag', 'retrieval augmented'],
        'Stable Diffusion': ['stable diffusion', 'стейбл диффьюжн'],
        'Midjourney': ['midjourney', 'миджорни'],
    }
    
    found_skills = []
    for skill, keywords in skills_keywords.items():
        if any(keyword in description_lower for keyword in keywords):
            found_skills.append(skill)
    
    return found_skills

def analyze_period(csv_file):
    """Анализ данных за конкретный период"""
    if not os.path.exists(csv_file):
        print(f"⚠️  Файл {csv_file} не найден, пропускаем...")
        return None
    
    df = pd.read_csv(csv_file)
    
    if df.empty:
        print(f"⚠️  Файл {csv_file} пустой, пропускаем...")
        return None
    
    df = clean_salary(df)
    
    # Основные метрики
    count = len(df)
    
    # Зарплаты
    salary_data = df['salary_avg'].dropna()
    median_salary = int(salary_data.median()) if len(salary_data) > 0 else 0
    mean_salary = int(salary_data.mean()) if len(salary_data) > 0 else 0
    salary_std = int(salary_data.std()) if len(salary_data) > 0 else 0
    salary_q1 = int(salary_data.quantile(0.25)) if len(salary_data) > 0 else 0
    salary_q3 = int(salary_data.quantile(0.75)) if len(salary_data) > 0 else 0
    
    # Извлекаем навыки из описаний
    df['extracted_skills'] = df['description'].apply(extract_skills_from_description)
    all_skills = df['extracted_skills'].explode().dropna()
    top_10_skills = all_skills.value_counts().head(10)
    
    # Специфические навыки LLM/AI
    llm_keywords = ['ChatGPT', 'LLM', 'Prompt Engineering', 'GPT', 'RAG']
    df['has_llm_skills'] = df['extracted_skills'].apply(lambda x: any(skill in x for skill in llm_keywords))
    llm_percentage = (df['has_llm_skills'].sum() / len(df) * 100) if len(df) > 0 else 0
    
    # Опыт
    exp_order = ["Нет опыта", "От 1 года до 3 лет", "От 3 до 6 лет", "Более 6 лет"]
    exp_dist = df["experience"].value_counts().reindex(exp_order, fill_value=0)
    
    # Города
    top_cities = df["area"].value_counts().head(10)
    
    # Динамика по месяцам
    df['published_at'] = pd.to_datetime(df['published_at'], errors='coerce')
    df['year_month'] = df['published_at'].dt.to_period('M')
    monthly_count = df.groupby('year_month').size()
    
    # Распределение по типу занятости
    employment_dist = df['employment'].value_counts()
    
    # Распределение по графику работы
    schedule_dist = df['schedule'].value_counts()
    
    return {
        "count": count,
        "median_salary": median_salary,
        "mean_salary": mean_salary,
        "salary_std": salary_std,
        "salary_q1": salary_q1,
        "salary_q3": salary_q3,
        "top_10_skills": top_10_skills,
        "top_cities": top_cities,
        "exp_dist": exp_dist,
        "monthly_count": monthly_count,
        "employment_dist": employment_dist,
        "schedule_dist": schedule_dist,
        "llm_percentage": llm_percentage,
        "df": df,
    }

def calculate_indices(metrics_2023, metrics_2024_2025):
    """Расчет индексов и изменений между периодами"""
    
    # Прирост вакансий
    vacancy_growth = ((metrics_2024_2025["count"] - metrics_2023["count"]) / metrics_2023["count"] * 100) if metrics_2023["count"] > 0 else 0
    
    # Прирост зарплаты
    salary_growth = ((metrics_2024_2025["median_salary"] - metrics_2023["median_salary"]) / metrics_2023["median_salary"] * 100) if metrics_2023["median_salary"] > 0 else 0
    
    # Изменение LLM-навыков
    llm_growth = metrics_2024_2025["llm_percentage"] - metrics_2023["llm_percentage"]
    
    # Индекс проникновения LLM
    llm_penetration_2023 = metrics_2023["llm_percentage"]
    llm_penetration_2024 = metrics_2024_2025["llm_percentage"]
    
    return {
        "vacancy_growth": vacancy_growth,
        "salary_growth": salary_growth,
        "llm_growth": llm_growth,
        "llm_penetration_2023": llm_penetration_2023,
        "llm_penetration_2024": llm_penetration_2024,
    }

def save_metrics(metrics_by_period, indices, out_csv="ai_jobs_metrics.csv"):
    """Сохранение метрик в CSV"""
    rows = []
    for key, metrics in metrics_by_period.items():
        if metrics is None:
            continue
        row = {
            "period": key,
            "count": metrics["count"],
            "median_salary": metrics["median_salary"],
            "mean_salary": metrics["mean_salary"],
            "salary_std": metrics["salary_std"],
            "salary_q1": metrics["salary_q1"],
            "salary_q3": metrics["salary_q3"],
            "llm_percentage": round(metrics["llm_percentage"], 2),
            "top_skills": ", ".join(metrics["top_10_skills"].index[:5]),
            "cities": ", ".join(metrics["top_cities"].index[:5]),
        }
        rows.append(row)
    
    # Добавляем исторические данные
    hist = HISTORICAL_DATA["2019-2022"]
    rows.insert(0, {
        "period": "2019-2022 (historical)",
        "count": hist["count_estimate"],
        "median_salary": hist["median_salary"],
        "mean_salary": hist["mean_salary"],
        "salary_std": 0,
        "salary_q1": 0,
        "salary_q3": 0,
        "llm_percentage": 0,
        "top_skills": ", ".join(hist["top_skills"][:5]),
        "cities": ", ".join(hist["top_cities"][:5]),
    })
    
    df_metrics = pd.DataFrame(rows)
    df_metrics.to_csv(out_csv, index=False, encoding='utf-8-sig')
    
    # Сохраняем также индексы
    if indices:
        df_indices = pd.DataFrame([indices])
        df_indices.to_csv("ai_jobs_indices.csv", index=False, encoding='utf-8-sig')

def make_graphs(metrics_by_period, indices):
    """Создание визуализаций"""
    os.makedirs("figures", exist_ok=True)
    
    # Настройки стиля
    sns.set_style("whitegrid")
    colors = ['#95a5a6', '#3498db', '#e74c3c', '#2ecc71', '#f39c12', '#9b59b6']
    
    # Фильтруем только реальные периоды (для которых есть собранные данные)
    real_periods = [p for p in metrics_by_period.keys() if metrics_by_period[p] is not None]
    
    print(f"\n📊 Создание графиков для периодов: {', '.join(real_periods)}")
    
    # ===================================================================
    # БЛОК 1: СРАВНИТЕЛЬНЫЕ ГРАФИКИ С ИСТОРИЧЕСКИМИ ДАННЫМИ
    # ===================================================================
    
    if len(real_periods) > 0:
        # Добавляем исторические данные для контекста
        hist = HISTORICAL_DATA["2019-2022"]
        
        # Подготовка данных
        all_periods_labels = ["2019-2022\n(оценка)"] + real_periods
        all_counts = [hist["count_estimate"]] + [metrics_by_period[p]["count"] for p in real_periods]
        all_median_salaries = [hist["median_salary"]] + [metrics_by_period[p]["median_salary"] for p in real_periods]
        all_mean_salaries = [hist["mean_salary"]] + [metrics_by_period[p]["mean_salary"] for p in real_periods]
        
        # 1. УЛУЧШЕННОЕ СРАВНЕНИЕ КОЛИЧЕСТВА ВАКАНСИЙ
        fig, ax = plt.subplots(figsize=(14, 8))
        x_pos = np.arange(len(all_periods_labels))
        bars = ax.bar(x_pos, all_counts, 
                      color=[colors[0]] + colors[1:len(all_counts)], 
                      alpha=0.85, edgecolor='black', linewidth=2)
        
        # Паттерн для исторических данных
        bars[0].set_hatch('//')
        bars[0].set_alpha(0.5)
        
        ax.set_xticks(x_pos)
        ax.set_xticklabels(all_periods_labels, fontsize=12, fontweight='bold')
        ax.set_ylabel('Количество вакансий', fontsize=14, fontweight='bold')
        ax.set_title('Динамика количества ИИ-вакансий в России', fontsize=16, fontweight='bold', pad=20)
        ax.grid(axis='y', alpha=0.3, linestyle='--', linewidth=1)
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        
        # Значения над столбцами
        for i, (bar, count) in enumerate(zip(bars, all_counts)):
            height = bar.get_height()
            count_formatted = f'{int(count):,}'.replace(',', ' ')
            label_y_offset = 100 if i == 0 else 200
            ax.text(bar.get_x() + bar.get_width()/2., height + label_y_offset,
                    count_formatted,
                    ha='center', va='bottom', fontsize=13, fontweight='bold')
            
            # Процент роста относительно базы
            if i > 0:
                base = all_counts[0]
                growth = ((count - base) / base * 100)
                ax.text(bar.get_x() + bar.get_width()/2., height * 0.5,
                        f'↑{growth:.0f}%' if growth > 0 else f'↓{abs(growth):.0f}%',
                        ha='center', va='center', fontsize=11, fontweight='bold',
                        color='white', 
                        bbox=dict(boxstyle='round,pad=0.4', 
                                 facecolor='#27ae60' if growth > 0 else '#e74c3c', 
                                 alpha=0.9))
        
        plt.tight_layout()
        plt.savefig("figures/vacancy_count_comparison.png", dpi=300, bbox_inches='tight')
        plt.close()
        print("  ✓ vacancy_count_comparison.png")
        
        # 2. УЛУЧШЕННОЕ СРАВНЕНИЕ ЗАРПЛАТ (медианная и средняя)
        fig, ax = plt.subplots(figsize=(14, 8))
        x_pos = np.arange(len(all_periods_labels))
        width = 0.38
        
        bars1 = ax.bar(x_pos - width/2, all_median_salaries, width, 
                       label='Медианная зарплата', 
                       color='#3498db', alpha=0.85, edgecolor='black', linewidth=1.5)
        bars2 = ax.bar(x_pos + width/2, all_mean_salaries, width,
                       label='Средняя зарплата', 
                       color='#e74c3c', alpha=0.85, edgecolor='black', linewidth=1.5)
        
        # Паттерн для исторических данных
        bars1[0].set_hatch('//')
        bars1[0].set_alpha(0.5)
        bars2[0].set_hatch('//')
        bars2[0].set_alpha(0.5)
        
        ax.set_xticks(x_pos)
        ax.set_xticklabels(all_periods_labels, fontsize=12, fontweight='bold')
        ax.set_ylabel('Зарплата (₽)', fontsize=14, fontweight='bold')
        ax.set_title('Динамика медианной и средней зарплаты', fontsize=16, fontweight='bold', pad=20)
        ax.legend(fontsize=12, loc='upper left', framealpha=0.9)
        ax.grid(axis='y', alpha=0.3, linestyle='--', linewidth=1)
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        
        # Значения над столбцами
        for bars in [bars1, bars2]:
            for i, bar in enumerate(bars):
                height = bar.get_height()
                if height > 0:
                    salary_formatted = f'{int(height):,}'.replace(',', ' ')
                    ax.text(bar.get_x() + bar.get_width()/2., height + 3000,
                            salary_formatted,
                            ha='center', va='bottom', fontsize=10, fontweight='bold')
        
        plt.tight_layout()
        plt.savefig("figures/salary_comparison.png", dpi=300, bbox_inches='tight')
        plt.close()
        print("  ✓ salary_comparison.png")
        
        # 3. ТРЕНД ЗАРПЛАТ (линейный график)
        fig, ax = plt.subplots(figsize=(14, 8))
        ax.plot(all_periods_labels, all_median_salaries, 
                marker='o', linewidth=4, markersize=14, 
                color='#3498db', label='Медианная зарплата',
                markeredgecolor='black', markeredgewidth=2)
        ax.fill_between(range(len(all_periods_labels)), all_median_salaries, 
                        alpha=0.25, color='#3498db')
        
        # Пунктир для исторических данных
        ax.plot([0, 1], [all_median_salaries[0], all_median_salaries[1]], 
                'b--', linewidth=2, alpha=0.5, label='Экстраполяция')
        
        ax.set_ylabel('Медианная зарплата (₽)', fontsize=14, fontweight='bold')
        ax.set_xlabel('Период', fontsize=14, fontweight='bold')
        ax.set_title('Тренд медианной зарплаты по периодам', fontsize=16, fontweight='bold', pad=20)
        ax.grid(True, alpha=0.3, linestyle='--', linewidth=1)
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.legend(fontsize=12, loc='upper left')
        
        # Значения в точках
        for i, (period, salary) in enumerate(zip(all_periods_labels, all_median_salaries)):
            salary_formatted = f'{int(salary):,}'.replace(',', ' ') + ' ₽'
            is_estimate = i == 0
            ax.annotate(salary_formatted, 
                        xy=(i, salary), 
                        xytext=(0, 15),
                        textcoords='offset points',
                        ha='center',
                        fontsize=11,
                        fontweight='bold',
                        bbox=dict(boxstyle='round,pad=0.6', 
                                 facecolor='#ecf0f1' if is_estimate else 'white', 
                                 edgecolor='#3498db', 
                                 linewidth=2,
                                 alpha=0.9))
        
        plt.tight_layout()
        plt.savefig("figures/salary_trend.png", dpi=300, bbox_inches='tight')
        plt.close()
        print("  ✓ salary_trend.png")
        
        # 4. РОСТ ОТНОСИТЕЛЬНО БАЗОВОГО ПЕРИОДА (БЕЗ базового периода на графике)
        if len(all_counts) > 1:  # Если есть периоды для сравнения
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 7))
            
            # Только периоды с реальными данными (без 2019-2022)
            comparison_periods = all_periods_labels[1:]  # Убираем первый элемент
            
            # Рост вакансий (только для реальных периодов)
            vacancy_growth_pct = [((count - all_counts[0]) / all_counts[0] * 100) for count in all_counts[1:]]
            colors_growth = ['#27ae60' if x > 0 else '#e74c3c' for x in vacancy_growth_pct]
            bars = ax1.bar(comparison_periods, vacancy_growth_pct, 
                          color=colors_growth, alpha=0.85, edgecolor='black', linewidth=2)
            
            ax1.set_ylabel('Рост относительно 2019-2022 (%)', fontsize=13, fontweight='bold')
            ax1.set_title('Рост количества вакансий', fontsize=15, fontweight='bold', pad=15)
            ax1.grid(axis='y', alpha=0.3, linestyle='--')
            ax1.axhline(y=0, color='black', linestyle='-', linewidth=1.5)
            ax1.spines['top'].set_visible(False)
            ax1.spines['right'].set_visible(False)
            
            # Добавляем референсную линию базы
            ax1.text(0.02, 0.98, 'База: 2019-2022\n(оценка)',
                    transform=ax1.transAxes,
                    fontsize=10,
                    verticalalignment='top',
                    bbox=dict(boxstyle='round,pad=0.5', 
                             facecolor='#ecf0f1', 
                             edgecolor='#95a5a6',
                             linewidth=1.5,
                             alpha=0.9))
            
            for i, (bar, pct) in enumerate(zip(bars, vacancy_growth_pct)):
                height = bar.get_height()
                # Абсолютное значение для подписи
                abs_change = int(all_counts[0] * pct / 100)
                label = f'{pct:+.0f}%\n({abs_change:+,} вак.)'.replace(',', ' ')
                
                ax1.text(bar.get_x() + bar.get_width()/2., 
                        height + (10 if height > 0 else -10),
                        label,
                        ha='center', 
                        va='bottom' if height > 0 else 'top', 
                        fontsize=11, 
                        fontweight='bold',
                        bbox=dict(boxstyle='round,pad=0.4',
                                 facecolor='white',
                                 edgecolor=bar.get_facecolor(),
                                 linewidth=1.5,
                                 alpha=0.9))
            
            # Рост зарплат (только для реальных периодов)
            salary_growth_pct = [((salary - all_median_salaries[0]) / all_median_salaries[0] * 100) for salary in all_median_salaries[1:]]
            colors_growth = ['#27ae60' if x > 0 else '#e74c3c' for x in salary_growth_pct]
            bars = ax2.bar(comparison_periods, salary_growth_pct, 
                          color=colors_growth, alpha=0.85, edgecolor='black', linewidth=2)
            
            ax2.set_ylabel('Рост относительно 2019-2022 (%)', fontsize=13, fontweight='bold')
            ax2.set_title('Рост медианной зарплаты', fontsize=15, fontweight='bold', pad=15)
            ax2.grid(axis='y', alpha=0.3, linestyle='--')
            ax2.axhline(y=0, color='black', linestyle='-', linewidth=1.5)
            ax2.spines['top'].set_visible(False)
            ax2.spines['right'].set_visible(False)
            
            # Добавляем референсную линию базы
            ax2.text(0.02, 0.98, 'База: 2019-2022\n(150 000 ₽)',
                    transform=ax2.transAxes,
                    fontsize=10,
                    verticalalignment='top',
                    bbox=dict(boxstyle='round,pad=0.5', 
                             facecolor='#ecf0f1', 
                             edgecolor='#95a5a6',
                             linewidth=1.5,
                             alpha=0.9))
            
            for i, (bar, pct) in enumerate(zip(bars, salary_growth_pct)):
                height = bar.get_height()
                # Абсолютное значение для подписи
                abs_change = int(all_median_salaries[0] * pct / 100)
                label = f'{pct:+.0f}%\n({abs_change:+,} ₽)'.replace(',', ' ')
                
                ax2.text(bar.get_x() + bar.get_width()/2., 
                        height + (2 if height > 0 else -2),
                        label,
                        ha='center', 
                        va='bottom' if height > 0 else 'top', 
                        fontsize=11, 
                        fontweight='bold',
                        bbox=dict(boxstyle='round,pad=0.4',
                                 facecolor='white',
                                 edgecolor=bar.get_facecolor(),
                                 linewidth=1.5,
                                 alpha=0.9))
            
            plt.tight_layout()
            plt.savefig("figures/growth_comparison.png", dpi=300, bbox_inches='tight')
            plt.close()
            print("  ✓ growth_comparison.png")
    
    # ===================================================================
    # БЛОК 2: ПОМЕСЯЧНАЯ ДИНАМИКА (объединенная за весь период)
    # ===================================================================
    
    if len(real_periods) > 0:
        # Объединяем все данные по месяцам
        all_monthly_data = []
        for period in real_periods:
            if metrics_by_period[period] and len(metrics_by_period[period]["monthly_count"]) > 0:
                monthly = metrics_by_period[period]["monthly_count"]
                all_monthly_data.append(monthly)
        
        if all_monthly_data:
            # Соединяем все месячные данные
            combined_monthly = pd.concat(all_monthly_data).sort_index()
            
            # График помесячной динамики
            fig, ax = plt.subplots(figsize=(16, 7))
            combined_monthly.plot(ax=ax, kind='line', marker='o', 
                                 color='#e74c3c', linewidth=2.5, markersize=6,
                                 markerfacecolor='white', markeredgecolor='#e74c3c', 
                                 markeredgewidth=2)
            
            ax.set_ylabel('Количество вакансий', fontsize=13, fontweight='bold')
            ax.set_xlabel('Месяц', fontsize=13, fontweight='bold')
            ax.set_title('Помесячная динамика публикации ИИ-вакансий', 
                        fontsize=16, fontweight='bold', pad=20)
            ax.grid(True, alpha=0.3, linestyle='--')
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            
            # Добавляем скользящее среднее (если данных достаточно)
            if len(combined_monthly) > 3:
                ma = combined_monthly.rolling(window=3, center=True).mean()
                ax.plot(ma.index, ma.values, '--', color='#3498db', 
                       linewidth=2.5, alpha=0.7, label='Скользящее среднее (3 мес.)')
                ax.legend(fontsize=11, loc='upper left')
            
            plt.xticks(rotation=45, ha='right')
            plt.tight_layout()
            plt.savefig("figures/monthly_all_periods.png", dpi=300, bbox_inches='tight')
            plt.close()
            print("  ✓ monthly_all_periods.png")
    
    # ===================================================================
    # БЛОК 3: ПРОНИКНОВЕНИЕ LLM
    # ===================================================================
    
    if indices and len(real_periods) >= 2:
        fig, ax = plt.subplots(figsize=(14, 8))
        llm_periods = ["2019-2022\n(оценка)", "2023", "2024-2025"]
        llm_data = [0, indices["llm_penetration_2023"], indices["llm_penetration_2024"]]
        
        bars = ax.bar(range(len(llm_data)), llm_data, 
                      color=['#95a5a6', '#3498db', '#e74c3c'], 
                      alpha=0.85, edgecolor='black', linewidth=2)
        
        # Паттерн для оценки
        bars[0].set_hatch('//')
        bars[0].set_alpha(0.5)
        
        ax.set_xticks(range(len(llm_data)))
        ax.set_xticklabels(llm_periods, fontsize=12, fontweight='bold')
        ax.set_ylabel('% вакансий с LLM-навыками', fontsize=14, fontweight='bold')
        ax.set_title('Проникновение LLM-технологий в вакансии', 
                    fontsize=16, fontweight='bold', pad=20)
        ax.grid(axis='y', alpha=0.3, linestyle='--')
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        
        for i, (bar, pct) in enumerate(zip(bars, llm_data)):
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height + 0.5,
                    f'{height:.1f}%',
                    ha='center', va='bottom', fontsize=13, fontweight='bold')
        
        # Линия тренда
        ax.plot(range(len(llm_data)), llm_data, 'o-', 
               color='#9b59b6', linewidth=3, markersize=8, alpha=0.6, label='Тренд')
        ax.legend(fontsize=12, loc='upper left')
        
        plt.tight_layout()
        plt.savefig("figures/llm_penetration.png", dpi=300, bbox_inches='tight')
        plt.close()
        print("  ✓ llm_penetration.png")
    
    # ===================================================================
    # БЛОК 4: ГРАФИКИ ПО КАЖДОМУ ПЕРИОДУ
    # ===================================================================
    
    for period in real_periods:
        metrics = metrics_by_period[period]
        if metrics is None:
            continue
            
        period_clean = period.replace("-", "_").replace(" ", "_")
        print(f"\n  Период {period}:")
        
        # Топ-10 навыков
        if len(metrics["top_10_skills"]) > 0:
            plt.figure(figsize=(11, 8))
            metrics["top_10_skills"].plot(kind="barh", color='#3498db', 
                                         alpha=0.8, edgecolor='black', linewidth=1.2)
            plt.xlabel('Количество упоминаний', fontsize=13, fontweight='bold')
            plt.title(f'Топ-10 востребованных навыков ({period})', 
                     fontsize=15, fontweight='bold')
            plt.grid(axis='x', alpha=0.3, linestyle='--')
            plt.gca().spines['top'].set_visible(False)
            plt.gca().spines['right'].set_visible(False)
            plt.tight_layout()
            plt.savefig(f"figures/top_skills_{period_clean}.png", dpi=300, bbox_inches='tight')
            plt.close()
            print(f"    ✓ top_skills_{period_clean}.png")
        
        # Топ-10 городов
        if len(metrics["top_cities"]) > 0:
            plt.figure(figsize=(11, 8))
            metrics["top_cities"].head(10).plot(kind="bar", color='#2ecc71', 
                                               alpha=0.8, edgecolor='black', linewidth=1.2)
            plt.ylabel('Количество вакансий', fontsize=13, fontweight='bold')
            plt.xlabel('')
            plt.title(f'Топ-10 городов по количеству вакансий ({period})', 
                     fontsize=15, fontweight='bold')
            plt.xticks(rotation=45, ha='right')
            plt.grid(axis='y', alpha=0.3, linestyle='--')
            plt.gca().spines['top'].set_visible(False)
            plt.gca().spines['right'].set_visible(False)
            plt.tight_layout()
            plt.savefig(f"figures/top_cities_{period_clean}.png", dpi=300, bbox_inches='tight')
            plt.close()
            print(f"    ✓ top_cities_{period_clean}.png")
        
        # Распределение по опыту
        if len(metrics["exp_dist"]) > 0:
            plt.figure(figsize=(11, 7))
            metrics["exp_dist"].plot(kind="bar", color='#f39c12', 
                                    alpha=0.8, edgecolor='black', linewidth=1.2)
            plt.ylabel('Количество вакансий', fontsize=13, fontweight='bold')
            plt.xlabel('')
            plt.title(f'Распределение вакансий по опыту работы ({period})', 
                     fontsize=15, fontweight='bold')
            plt.xticks(rotation=45, ha='right')
            plt.grid(axis='y', alpha=0.3, linestyle='--')
            plt.gca().spines['top'].set_visible(False)
            plt.gca().spines['right'].set_visible(False)
            plt.tight_layout()
            plt.savefig(f"figures/exp_dist_{period_clean}.png", dpi=300, bbox_inches='tight')
            plt.close()
            print(f"    ✓ exp_dist_{period_clean}.png")
        
        # ОБНОВЛЕННАЯ ДИНАМИКА ПО МЕСЯЦАМ
        if len(metrics["monthly_count"]) > 0:
            fig, ax = plt.subplots(figsize=(16, 8))
            
            monthly_data = metrics["monthly_count"]
            
            # Основной график
            monthly_data.plot(ax=ax, kind='line', marker='o', 
                             color='#e74c3c', linewidth=3.5, markersize=9,
                             markerfacecolor='white', markeredgecolor='#e74c3c',
                             markeredgewidth=2.5, label='Количество вакансий')
            
            # Заливка под графиком
            ax.fill_between(range(len(monthly_data)), monthly_data.values, 
                           alpha=0.2, color='#e74c3c')
            
            # Скользящее среднее (если данных больше 2 месяцев)
            if len(monthly_data) > 2:
                window = min(3, len(monthly_data))
                ma = monthly_data.rolling(window=window, center=True).mean()
                ax.plot(ma.index, ma.values, '--', color='#3498db', 
                       linewidth=3, alpha=0.8, label=f'Скользящее среднее ({window} мес.)')
            
            # Среднее значение за период
            mean_value = monthly_data.mean()
            ax.axhline(y=mean_value, color='#27ae60', linestyle='-.', 
                      linewidth=2.5, alpha=0.7, label=f'Среднее: {int(mean_value)}')
            
            ax.set_ylabel('Количество вакансий', fontsize=14, fontweight='bold')
            ax.set_xlabel('Месяц', fontsize=14, fontweight='bold')
            ax.set_title(f'Помесячная динамика публикации вакансий ({period})', 
                        fontsize=16, fontweight='bold', pad=20)
            
            # Сетка и стиль
            ax.grid(True, alpha=0.3, linestyle='--', linewidth=1)
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            ax.legend(fontsize=12, loc='best', framealpha=0.95)
            
            # Поворот меток оси X
            plt.xticks(rotation=45, ha='right', fontsize=10)
            
            # Добавляем аннотации максимума и минимума
            max_idx = monthly_data.idxmax()
            max_val = monthly_data.max()
            min_idx = monthly_data.idxmin()
            min_val = monthly_data.min()
            
            # Находим индекс для аннотации
            max_x = list(monthly_data.index).index(max_idx)
            min_x = list(monthly_data.index).index(min_idx)
            
            # Аннотация максимума
            ax.annotate(f'Макс: {int(max_val)}', 
                       xy=(max_x, max_val), 
                       xytext=(10, 10),
                       textcoords='offset points',
                       fontsize=11,
                       fontweight='bold',
                       color='#e74c3c',
                       bbox=dict(boxstyle='round,pad=0.5', 
                                facecolor='white', 
                                edgecolor='#e74c3c', 
                                linewidth=2,
                                alpha=0.9),
                       arrowprops=dict(arrowstyle='->', 
                                      color='#e74c3c', 
                                      lw=2))
            
            # Аннотация минимума
            ax.annotate(f'Мин: {int(min_val)}', 
                       xy=(min_x, min_val), 
                       xytext=(10, -25),
                       textcoords='offset points',
                       fontsize=11,
                       fontweight='bold',
                       color='#3498db',
                       bbox=dict(boxstyle='round,pad=0.5', 
                                facecolor='white', 
                                edgecolor='#3498db', 
                                linewidth=2,
                                alpha=0.9),
                       arrowprops=dict(arrowstyle='->', 
                                      color='#3498db', 
                                      lw=2))
            
            # Статистика в углу
            stats_text = (
                f'Статистика за период:\n'
                f'• Всего вакансий: {int(monthly_data.sum())}\n'
                f'• Среднее в месяц: {int(mean_value)}\n'
                f'• Медиана: {int(monthly_data.median())}\n'
                f'• Размах: {int(max_val - min_val)} ({((max_val - min_val) / min_val * 100):.1f}%)'
            )
            
            ax.text(0.02, 0.98, stats_text,
                   transform=ax.transAxes,
                   fontsize=10,
                   verticalalignment='top',
                   bbox=dict(boxstyle='round,pad=0.8', 
                            facecolor='#ecf0f1', 
                            edgecolor='#34495e',
                            linewidth=2,
                            alpha=0.95))
            
            plt.tight_layout()
            plt.savefig(f"figures/monthly_{period_clean}.png", dpi=300, bbox_inches='tight')
            plt.close()
            print(f"    ✓ monthly_{period_clean}.png")
    
    total_graphs = 5 + 1 + (1 if indices else 0) + len(real_periods) * 4
    print(f"\n✅ Всего создано {total_graphs} графиков\n")

def print_summary(metrics_by_period, indices):
    """Вывод краткой сводки в консоль"""
    print("\n" + "="*70)
    print("  📊 СВОДКА АНАЛИЗА")
    print("="*70 + "\n")
    
    for period, metrics in metrics_by_period.items():
        if metrics is None:
            continue
        print(f"📅 {period}:")
        print(f"   • Вакансий: {metrics['count']:,}".replace(',', ' '))
        print(f"   • Медианная зарплата: {metrics['median_salary']:,} ₽".replace(',', ' '))
        print(f"   • Средняя зарплата: {metrics['mean_salary']:,} ₽".replace(',', ' '))
        print(f"   • LLM-навыки: {metrics['llm_percentage']:.1f}% вакансий")
        print(f"   • Топ-3 навыка: {', '.join(metrics['top_10_skills'].index[:3])}")
        print()
    
    if indices:
        print("📈 ИЗМЕНЕНИЯ (2023 → 2024-2025):")
        print(f"   • Рост вакансий: {indices['vacancy_growth']:+.1f}%")
        print(f"   • Рост зарплаты: {indices['salary_growth']:+.1f}%")
        print(f"   • Рост LLM-навыков: {indices['llm_growth']:+.1f} п.п.")
        print()
    
    print("="*70 + "\n")

def main():
    print("\n" + "="*70)
    print("  🔬 АНАЛИЗ ВЛИЯНИЯ ИИ НА РЫНОК ТРУДА")
    print("="*70 + "\n")
    
    metrics_by_period = {}
    
    for csv_file in CSV_FILES:
        period = csv_file.replace("ai_jobs_", "").replace(".csv", "").replace("_", "-")
        print(f"📂 Обрабатываю {csv_file} -> период {period}")
        metrics = analyze_period(csv_file)
        if metrics:
            metrics_by_period[period] = metrics
    
    # Расчет индексов (если есть оба периода)
    indices = None
    if "2023" in metrics_by_period and "2024-2025" in metrics_by_period:
        indices = calculate_indices(metrics_by_period["2023"], metrics_by_period["2024-2025"])
    
    # Графики
    print("\n📊 Создание визуализаций...")
    make_graphs(metrics_by_period, indices)
    
    # Сохранение метрик
    print("💾 Сохранение метрик...")
    save_metrics(metrics_by_period, indices)
    
    # Сводка
    print_summary(metrics_by_period, indices)
    
    print("✅ Анализ завершен!")
    print("   • Метрики: ai_jobs_metrics.csv")
    print("   • Индексы: ai_jobs_indices.csv")
    print("   • Графики: figures/")
    print()

if __name__ == "__main__":
    main()
