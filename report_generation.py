"""
report_generation.py (РУСИФИЦИРОВАННАЯ ВЕРСИЯ)

Генерирует HTML отчет с результатами анализа рынка ИИ-вакансий.
Поддержка всех периодов с детальными графиками.
"""

import pandas as pd
from jinja2 import Environment, FileSystemLoader
import shutil
import os
from datetime import datetime

def copy_figures_to_report():
    """Копируем рисунки в папку report_figures"""
    os.makedirs("report_figures", exist_ok=True)
    
    if not os.path.exists("figures"):
        print("⚠️  Папка figures/ не найдена. Сначала запустите data_analysis.py")
        return False
    
    for fname in os.listdir("figures"):
        if fname.endswith('.png'):
            shutil.copyfile(
                os.path.join("figures", fname), 
                os.path.join("report_figures", fname)
            )
    return True

def load_metrics():
    """Загрузка метрик и индексов"""
    metrics_csv = "ai_jobs_metrics.csv"
    indices_csv = "ai_jobs_indices.csv"
    
    if not os.path.exists(metrics_csv):
        print(f"❌ Файл {metrics_csv} не найден!")
        return None, None
    
    df_metrics = pd.read_csv(metrics_csv)
    
    df_indices = None
    if os.path.exists(indices_csv):
        df_indices = pd.read_csv(indices_csv)
    
    return df_metrics, df_indices

def get_available_periods():
    """Определяем доступные периоды по наличию графиков"""
    periods = []
    
    if not os.path.exists("figures"):
        return periods
    
    # Ищем графики по паттерну
    files = os.listdir("figures")
    
    # Извлекаем периоды из названий файлов
    period_patterns = set()
    for fname in files:
        if fname.startswith("top_skills_"):
            period = fname.replace("top_skills_", "").replace(".png", "")
            period_patterns.add(period)
    
    # Преобразуем обратно в читаемый формат
    period_mapping = {
        "2023": "2023",
        "2024_2025": "2024-2025",
        "2019_2022": "2019-2022"
    }
    
    for pattern in period_patterns:
        if pattern in period_mapping:
            periods.append({
                "name": period_mapping[pattern],
                "file_pattern": pattern
            })
    
    return sorted(periods, key=lambda x: x["name"])

def render_html(metrics_csv="ai_jobs_metrics.csv"):
    """Генерация HTML отчета"""
    
    print("\n" + "="*70)
    print("  📄 ГЕНЕРАЦИЯ HTML ОТЧЕТА")
    print("="*70 + "\n")
    
    # Копируем графики
    if not copy_figures_to_report():
        return
    
    # Загружаем метрики
    df_metrics, df_indices = load_metrics()
    if df_metrics is None:
        return
    
    # Определяем доступные периоды
    periods = get_available_periods()
    
    print(f"📊 Найдено периодов: {len(periods)}")
    for p in periods:
        print(f"   • {p['name']}")
    
    # Проверяем наличие сравнительных графиков
    has_comparison = os.path.exists("figures/vacancy_count_comparison.png")
    has_salary_comparison = os.path.exists("figures/salary_comparison.png")
    has_llm_penetration = os.path.exists("figures/llm_penetration.png")
    
    # Создаем Jinja2 окружение
    env = Environment(loader=FileSystemLoader('.'))
    
    # HTML шаблон
    template_str = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Отчет: Влияние ИИ на рынок труда в России</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body { 
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            background: #f5f7fa;
            padding: 20px;
        }
        
        .container {
            max-width: 1400px;
            margin: 0 auto;
            background: white;
            padding: 40px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        
        header {
            text-align: center;
            margin-bottom: 40px;
            padding-bottom: 30px;
            border-bottom: 3px solid #3498db;
        }
        
        h1 {
            color: #2c3e50;
            font-size: 2.5em;
            margin-bottom: 10px;
        }
        
        .subtitle {
            color: #7f8c8d;
            font-size: 1.2em;
            margin-top: 10px;
        }
        
        .meta {
            color: #95a5a6;
            font-size: 0.9em;
            margin-top: 15px;
        }
        
        h2 {
            color: #2c3e50;
            font-size: 2em;
            margin: 40px 0 20px 0;
            padding-bottom: 10px;
            border-bottom: 2px solid #ecf0f1;
        }
        
        h3 {
            color: #34495e;
            font-size: 1.5em;
            margin: 30px 0 15px 0;
        }
        
        .executive-summary {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 8px;
            margin: 30px 0;
        }
        
        .executive-summary h2 {
            color: white;
            border-bottom: 2px solid rgba(255,255,255,0.3);
        }
        
        .executive-summary p {
            font-size: 1.1em;
            margin: 15px 0;
        }
        
        /* ОБНОВЛЕННЫЕ СТИЛИ ТАБЛИЦЫ */
        .table-wrapper {
            width: 100%;
            overflow-x: auto;
            margin: 20px 0;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }
        
        table { 
            width: 100%;
            min-width: 100%;
            border-collapse: collapse;
            background: white;
            font-size: 0.9em;
        }
        
        th, td { 
            padding: 12px 8px;
            text-align: left;
            border-bottom: 1px solid #ecf0f1;
            word-wrap: break-word;
        }
        
        th {
            background: #3498db;
            color: white;
            font-weight: 600;
            font-size: 0.85em;
            letter-spacing: 0.3px;
            position: sticky;
            top: 0;
            z-index: 10;
        }
        
        /* Адаптивная ширина колонок */
        th:nth-child(1), td:nth-child(1) { width: 15%; } /* Период */
        th:nth-child(2), td:nth-child(2) { width: 8%; text-align: center; } /* Количество */
        th:nth-child(3), td:nth-child(3) { width: 10%; text-align: right; } /* Медианная зарплата */
        th:nth-child(4), td:nth-child(4) { width: 10%; text-align: right; } /* Средняя зарплата */
        th:nth-child(5), td:nth-child(5) { width: 8%; text-align: right; } /* Станд. откл */
        th:nth-child(6), td:nth-child(6) { width: 8%; text-align: right; } /* Q1 */
        th:nth-child(7), td:nth-child(7) { width: 8%; text-align: right; } /* Q3 */
        th:nth-child(8), td:nth-child(8) { width: 7%; text-align: center; } /* LLM % */
        th:nth-child(9), td:nth-child(9) { width: 13%; } /* Топ навыки */
        th:nth-child(10), td:nth-child(10) { width: 13%; } /* Города */
        
        tr:hover {
            background: #f8f9fa;
        }
        
        tr:last-child td {
            border-bottom: none;
        }
        
        .highlight-row {
            background: #fff3cd !important;
            font-weight: 600;
        }
        
        /* Форматирование чисел */
        .number {
            font-family: 'Courier New', monospace;
            font-weight: 500;
        }
        
        .fig {
            margin: 40px 0;
            text-align: center;
            background: #fafbfc;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.05);
        }
        
        .fig-title {
            font-weight: 600;
            font-size: 1.2em;
            color: #2c3e50;
            margin-bottom: 20px;
            display: block;
        }
        
        .fig img {
            max-width: 100%;
            height: auto;
            border-radius: 5px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }
        
        .period-section {
            margin: 50px 0;
            padding: 30px;
            background: #f8f9fa;
            border-radius: 8px;
            border-left: 5px solid #3498db;
        }
        
        .period-section h3 {
            color: #3498db;
            margin-top: 0;
        }
        
        .key-findings {
            background: #d4edda;
            border-left: 4px solid #28a745;
            padding: 20px;
            margin: 20px 0;
            border-radius: 4px;
        }
        
        .key-findings h3 {
            color: #155724;
            margin-top: 0;
        }
        
        .key-findings ul {
            margin: 15px 0 0 20px;
        }
        
        .key-findings li {
            margin: 10px 0;
            color: #155724;
        }
        
        .comparison-section {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
            margin: 30px 0;
        }
        
        .metric-card {
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 5px rgba(0,0,0,0.1);
            text-align: center;
        }
        
        .metric-label {
            font-size: 0.9em;
            color: #7f8c8d;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }
        
        .metric-value {
            font-size: 2.5em;
            font-weight: bold;
            color: #2c3e50;
            margin: 10px 0;
        }
        
        .metric-change {
            font-size: 1.1em;
            font-weight: 600;
        }
        
        .positive {
            color: #28a745;
        }
        
        .negative {
            color: #dc3545;
        }
        
        footer {
            margin-top: 60px;
            padding-top: 30px;
            border-top: 2px solid #ecf0f1;
            text-align: center;
            color: #95a5a6;
            font-size: 0.9em;
        }
        
        /* Адаптивность */
        @media screen and (max-width: 1200px) {
            table {
                font-size: 0.8em;
            }
            th, td {
                padding: 10px 6px;
            }
        }
        
        @media screen and (max-width: 768px) {
            .container {
                padding: 20px;
            }
            h1 {
                font-size: 1.8em;
            }
            .comparison-section {
                grid-template-columns: 1fr;
            }
            table {
                font-size: 0.7em;
            }
            th, td {
                padding: 8px 4px;
            }
        }
        
        @media print {
            body {
                background: white;
                padding: 0;
            }
            .container {
                box-shadow: none;
                padding: 20px;
                max-width: 100%;
            }
            .table-wrapper {
                overflow-x: visible;
            }
        }
    </style>
</head>
<body>
<div class="container">
    <header>
        <h1>🤖 Влияние ИИ на рынок труда в России</h1>
        <div class="subtitle">Аналитический отчет на основе данных hh.ru</div>
        <div class="meta">
            Сгенерировано: {{ generation_date }}<br>
            Периоды анализа: {{ periods_list }}
        </div>
    </header>

    <div class="executive-summary">
        <h2>📋 Основные положения</h2>
        <p>
            В отчете проведен комплексный анализ влияния технологий искусственного интеллекта 
            на рынок труда в России. Исследование охватывает динамику вакансий, изменение 
            требований к навыкам, зарплатные тренды и географическое распределение.
        </p>
        <p>
            <strong>Методология:</strong> Python-скрипты для сбора данных через API hh.ru, 
            статистический анализ, визуализация трендов. Данные собраны по {{ total_vacancies }} 
            уникальным вакансиям.
        </p>
        {% if has_indices %}
        <p>
            <strong>Ключевые находки:</strong> Рост вакансий на {{ vacancy_growth }}%, 
            рост медианной зарплаты на {{ salary_growth }}%, 
            проникновение LLM-навыков увеличилось на {{ llm_growth }} п.п.
        </p>
        {% endif %}
    </div>

    <h2>📊 Ключевые метрики по периодам</h2>
    <div class="table-wrapper">
        <table>
            <thead>
                <tr>
                    {% for col in df_metrics.columns %}
                    <th>{{ col }}</th>
                    {% endfor %}
                </tr>
            </thead>
            <tbody>
                {% for _, row in df_metrics.iterrows() %}
                <tr {% if 'исторические' in row[df_metrics.columns[0]]|string %}class="highlight-row"{% endif %}>
                    {% for col in df_metrics.columns %}
                    <td {% if loop.index > 1 and loop.index <= 8 %}class="number"{% endif %}>
                        {% if loop.index >= 2 and loop.index <= 7 %}
                            {{ "{:,}".format(row[col]|int).replace(',', ' ') if row[col] and row[col] != 0 else '—' }}
                        {% elif loop.index == 8 %}
                            {{ "%.1f%%"|format(row[col]) if row[col] else '0.0%' }}
                        {% else %}
                            {{ row[col] }}
                        {% endif %}
                    </td>
                    {% endfor %}
                </tr>
                {% endfor %}
            </tbody>
        </table>
    </div>

    {% if has_comparison %}
    <h2>📈 Сравнительный анализ</h2>
    
    <div class="fig">
        <span class="fig-title">Динамика количества вакансий</span>
        <img src="report_figures/vacancy_count_comparison.png" alt="Сравнение количества вакансий"/>
    </div>
    
    {% if has_salary_comparison %}
    <div class="fig">
        <span class="fig-title">Динамика медианной и средней зарплаты</span>
        <img src="report_figures/salary_comparison.png" alt="Сравнение зарплат"/>
    </div>
    
    <div class="fig">
        <span class="fig-title">Тренд медианной зарплаты по периодам</span>
        <img src="report_figures/salary_trend.png" alt="Тренд зарплат"/>
    </div>
    
    <div class="fig">
        <span class="fig-title">Рост метрик относительно периода 2019-2022</span>
        <img src="report_figures/growth_comparison.png" alt="Сравнение роста"/>
    </div>
    
    <!-- НОВЫЙ: Помесячная динамика -->
    <div class="fig">
        <span class="fig-title">Помесячная динамика за весь период наблюдения</span>
        <img src="report_figures/monthly_all_periods.png" alt="Помесячная динамика"/>
    </div>
    {% endif %}
    
    {% if has_llm_penetration %}
    <div class="fig">
        <span class="fig-title">Проникновение LLM-технологий</span>
        <img src="report_figures/llm_penetration.png" alt="LLM проникновение"/>
    </div>
    {% endif %}
    {% endif %}


    <h2>🔍 Детальный анализ по периодам</h2>

    {% for period_info in periods %}
    <div class="period-section">
        <h3>Период: {{ period_info.name }}</h3>
        
        <div class="fig">
            <span class="fig-title">Топ-10 навыков</span>
            <img src="report_figures/top_skills_{{ period_info.file_pattern }}.png" 
                 alt="Топ навыки {{ period_info.name }}"/>
        </div>
        
        <div class="fig">
            <span class="fig-title">Города-лидеры</span>
            <img src="report_figures/top_cities_{{ period_info.file_pattern }}.png" 
                 alt="Топ города {{ period_info.name }}"/>
        </div>
        
        <div class="fig">
            <span class="fig-title">Распределение по уровню опыта</span>
            <img src="report_figures/exp_dist_{{ period_info.file_pattern }}.png" 
                 alt="Опыт {{ period_info.name }}"/>
        </div>
        
        <div class="fig">
            <span class="fig-title">Динамика публикаций по месяцам</span>
            <img src="report_figures/monthly_{{ period_info.file_pattern }}.png" 
                 alt="Динамика {{ period_info.name }}"/>
        </div>
    </div>
    {% endfor %}

    <div class="key-findings">
        <h3>🎯 Ключевые выводы</h3>
        <ul>
            <li><strong>Рост спроса:</strong> Количество ИИ-вакансий демонстрирует устойчивый рост, 
                особенно заметный в период 2024-2025 гг.</li>
            
            <li><strong>Зарплатная премия:</strong> Специалисты с навыками работы с ИИ получают 
                значительно более высокие зарплаты по сравнению с рынком в целом.</li>
            
            <li><strong>LLM-революция:</strong> После появления ChatGPT (2022) наблюдается 
                взрывной рост требований к навыкам работы с большими языковыми моделями.</li>
            
            <li><strong>Востребованные навыки:</strong> Python, Machine Learning и Data Science 
                остаются базовыми требованиями. Новые навыки: Prompt Engineering, работа с LLM, 
                RAG-системы.</li>
            
            <li><strong>География:</strong> Москва и Санкт-Петербург сохраняют лидерство, 
                но наблюдается постепенное распространение ИИ-вакансий в регионы.</li>
            
            <li><strong>Опыт:</strong> Рынок нуждается преимущественно в middle и senior 
                специалистах, но растет спрос и на junior-позиции.</li>
            
            <li><strong>Трансформация профессий:</strong> Классические профессии адаптируются, 
                добавляя ИИ-инструменты в стек требований.</li>
        </ul>
    </div>

    <h2>💼 Рекомендации</h2>
    
    <h3>Для соискателей:</h3>
    <ul>
        <li>Изучайте Python и основы Machine Learning</li>
        <li>Осваивайте работу с LLM (ChatGPT, Claude, GPT-4)</li>
        <li>Развивайте навыки Prompt Engineering</li>
        <li>Следите за новыми инструментами (RAG, fine-tuning, агенты)</li>
        <li>Участвуйте в Open Source проектах по ИИ</li>
    </ul>
    
    <h3>Для работодателей:</h3>
    <ul>
        <li>Инвестируйте в обучение сотрудников работе с ИИ</li>
        <li>Пересматривайте зарплатные политики с учетом рыночных трендов</li>
        <li>Рассматривайте кандидатов из регионов (удаленка)</li>
        <li>Создавайте программы для junior-специалистов</li>
    </ul>
    
    <h3>Для образовательных учреждений:</h3>
    <ul>
        <li>Внедряйте курсы по ИИ и LLM в программы</li>
        <li>Сотрудничайте с индустрией для актуализации программ</li>
        <li>Фокусируйтесь на практических навыках</li>
    </ul>

    <h2>📚 Источники данных</h2>
    <ul>
        <li>API hh.ru - основной источник вакансий</li>
        <li>Исторические данные: исследования MADE + hh.ru (2015-2024)</li>
        <li>CNews: аналитика IT-рынка 2019-2020</li>
        <li>Habr Career: статистика по Data Science профессиям</li>
    </ul>

    <footer>
        <p>Отчет создан автоматически с помощью Python-скриптов</p>
        <p>Исследование проведено в образовательных целях</p>
        <p>&copy; {{ current_year }} | Анализ рынка труда в сфере ИИ</p>
    </footer>
</div>
</body>
</html>
"""
    
    # Подготовка данных для шаблона
    template_data = {
        "df_metrics": df_metrics,
        "periods": periods,
        "has_comparison": has_comparison,
        "has_salary_comparison": has_salary_comparison,
        "has_llm_penetration": has_llm_penetration,
        "has_indices": df_indices is not None,
        "generation_date": datetime.now().strftime("%d.%m.%Y %H:%M"),
        "current_year": datetime.now().year,
        "periods_list": ", ".join([p["name"] for p in periods]),
        "total_vacancies": int(df_metrics[df_metrics.columns[1]].sum()) if len(df_metrics.columns) > 1 else 0
    }
    
    # Добавляем индексы если есть
    if df_indices is not None and len(df_indices) > 0:
        # Извлекаем значения по названию показателя
        vacancy_growth_row = df_indices[df_indices[df_indices.columns[0]].str.contains('вакансий', case=False, na=False)]
        salary_growth_row = df_indices[df_indices[df_indices.columns[0]].str.contains('зарплаты', case=False, na=False)]
        llm_growth_row = df_indices[df_indices[df_indices.columns[0]].str.contains('LLM-навыков', case=False, na=False)]
        
        template_data.update({
            "vacancy_growth": f"{vacancy_growth_row.iloc[0, 1]:+.1f}" if len(vacancy_growth_row) > 0 else "—",
            "salary_growth": f"{salary_growth_row.iloc[0, 1]:+.1f}" if len(salary_growth_row) > 0 else "—",
            "llm_growth": f"{llm_growth_row.iloc[0, 1]:+.1f}" if len(llm_growth_row) > 0 else "—"
        })
    
    # Рендерим шаблон
    template = env.from_string(template_str)
    html = template.render(**template_data)
    
    # Сохраняем
    out_fn = "ai_jobs_report.html"
    with open(out_fn, "w", encoding="utf-8") as f:
        f.write(html)
    
    print(f"\n✅ HTML отчет сохранен: {out_fn}")
    print(f"   • Разделы: {len(periods)}")
    print(f"   • Сравнительные графики: {'Да' if has_comparison else 'Нет'}")
    print(f"   • Общий размер: {os.path.getsize(out_fn) / 1024:.1f} KB")
    print("\n💡 Откройте отчет командой:")
    print(f"   • Linux/macOS: open {out_fn}")
    print(f"   • Windows: start {out_fn}")
    print()

def main():
    render_html()

if __name__ == "__main__":
    main()
