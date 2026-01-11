# Makefile для проекта анализа влияния ИИ на рынок труда в России

# Переменные
PYTHON := python3
PIP := pip3
VENV := venv
VENV_ACTIVATE := $(VENV)/bin/activate

# Цвета для вывода
BLUE := \033[0;34m
GREEN := \033[0;32m
YELLOW := \033[0;33m
RED := \033[0;31m
NC := \033[0m # No Color

# Файлы данных
CSV_2019_2022 := ai_jobs_2019_2022.csv
CSV_2022_2025 := ai_jobs_2022_2025.csv
METRICS_CSV := ai_jobs_metrics.csv
REPORT_HTML := ai_jobs_report.html

.PHONY: help install venv collect analyze report all clean clean-data clean-figures clean-all run test

# По умолчанию показываем help
.DEFAULT_GOAL := help

## help: Показать это сообщение помощи
help:
	@echo "$(BLUE)═══════════════════════════════════════════════════════════$(NC)"
	@echo "$(BLUE)  Проект: Анализ влияния ИИ на рынок труда в России$(NC)"
	@echo "$(BLUE)═══════════════════════════════════════════════════════════$(NC)"
	@echo ""
	@echo "$(GREEN)Доступные команды:$(NC)"
	@echo ""
	@grep -E '^## ' Makefile | sed 's/## /  $(YELLOW)/' | sed 's/:/ $(NC)-/'
	@echo ""
	@echo "$(BLUE)═══════════════════════════════════════════════════════════$(NC)"

## venv: Создать виртуальное окружение Python
venv:
	@echo "$(BLUE)[1/2]$(NC) Создание виртуального окружения..."
	$(PYTHON) -m venv $(VENV)
	@echo "$(GREEN)✓$(NC) Виртуальное окружение создано: $(VENV)"
	@echo "$(YELLOW)Активируйте его командой:$(NC) source $(VENV_ACTIVATE)"

## install: Установить зависимости (требует активации venv)
install:
	@echo "$(BLUE)[1/1]$(NC) Установка зависимостей из requirements.txt..."
	$(PIP) install -r requirements.txt
	@echo "$(GREEN)✓$(NC) Все зависимости установлены"

## setup: Полная настройка проекта (venv + install)
setup: venv
	@echo "$(BLUE)[2/2]$(NC) Установка зависимостей в виртуальное окружение..."
	@bash -c "source $(VENV_ACTIVATE) && $(PIP) install --upgrade pip && $(PIP) install -r requirements.txt"
	@echo "$(GREEN)✓$(NC) Проект полностью настроен!"
	@echo "$(YELLOW)Активируйте окружение:$(NC) source $(VENV_ACTIVATE)"

## collect: Собрать данные с hh.ru (займет 10-30 минут)
collect:
	@echo "$(BLUE)[СБОР ДАННЫХ]$(NC) Запуск data_collection.py..."
	@echo "$(YELLOW)⚠ Это может занять 10-30 минут$(NC)"
	$(PYTHON) data_collection.py
	@echo "$(GREEN)✓$(NC) Данные собраны: $(CSV_2019_2022), $(CSV_2022_2025)"

## analyze: Проанализировать собранные данные и создать графики
analyze:
	@echo "$(BLUE)[АНАЛИЗ ДАННЫХ]$(NC) Запуск data_analysis.py..."
	@if [ ! -f $(CSV_2019_2022) ] || [ ! -f $(CSV_2022_2025) ]; then \
		echo "$(RED)✗ Ошибка:$(NC) CSV файлы не найдены. Сначала запустите: make collect"; \
		exit 1; \
	fi
	$(PYTHON) data_analysis.py
	@echo "$(GREEN)✓$(NC) Анализ завершен: $(METRICS_CSV), figures/"

## report: Сгенерировать HTML отчет
report:
	@echo "$(BLUE)[ГЕНЕРАЦИЯ ОТЧЕТА]$(NC) Запуск report_generation.py..."
	@if [ ! -f $(METRICS_CSV) ]; then \
		echo "$(RED)✗ Ошибка:$(NC) Файл метрик не найден. Сначала запустите: make analyze"; \
		exit 1; \
	fi
	$(PYTHON) report_generation.py
	@echo "$(GREEN)✓$(NC) Отчет создан: $(REPORT_HTML)"
	@echo "$(YELLOW)Откройте его в браузере:$(NC) open $(REPORT_HTML)"

## all: Выполнить весь pipeline (collect -> analyze -> report)
all: collect analyze report
	@echo ""
	@echo "$(GREEN)═══════════════════════════════════════════════════════════$(NC)"
	@echo "$(GREEN)  ✓ Весь процесс завершен успешно!$(NC)"
	@echo "$(GREEN)═══════════════════════════════════════════════════════════$(NC)"
	@echo ""
	@echo "$(BLUE)Результаты:$(NC)"
	@echo "  • CSV данные: $(CSV_2019_2022), $(CSV_2022_2025)"
	@echo "  • Метрики: $(METRICS_CSV)"
	@echo "  • Графики: figures/"
	@echo "  • HTML отчет: $(REPORT_HTML)"
	@echo ""

## run: Быстрый запуск всего pipeline (алиас для all)
run: all

## clean-data: Удалить CSV файлы с данными
clean-data:
	@echo "$(YELLOW)Удаление CSV файлов...$(NC)"
	@rm -f $(CSV_2019_2022) $(CSV_2022_2025) $(METRICS_CSV)
	@echo "$(GREEN)✓$(NC) CSV файлы удалены"

## clean-figures: Удалить папку с графиками
clean-figures:
	@echo "$(YELLOW)Удаление графиков...$(NC)"
	@rm -rf figures/ report_figures/
	@echo "$(GREEN)✓$(NC) Графики удалены"

## clean-report: Удалить HTML отчет
clean-report:
	@echo "$(YELLOW)Удаление отчета...$(NC)"
	@rm -f $(REPORT_HTML)
	@echo "$(GREEN)✓$(NC) Отчет удален"

## clean: Удалить все сгенерированные файлы (данные, графики, отчет)
clean: clean-data clean-figures clean-report
	@echo "$(GREEN)✓$(NC) Все временные файлы удалены"

## clean-all: Полная очистка (включая venv и __pycache__)
clean-all: clean
	@echo "$(YELLOW)Удаление виртуального окружения и кэша...$(NC)"
	@rm -rf $(VENV)
	@find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	@find . -type f -name "*.pyc" -delete 2>/dev/null || true
	@echo "$(GREEN)✓$(NC) Проект полностью очищен"

## test: Проверить установку зависимостей
test:
	@echo "$(BLUE)Проверка зависимостей...$(NC)"
	@$(PYTHON) -c "import requests; print('✓ requests')"
	@$(PYTHON) -c "import pandas; print('✓ pandas')"
	@$(PYTHON) -c "import tqdm; print('✓ tqdm')"
	@$(PYTHON) -c "import matplotlib; print('✓ matplotlib')"
	@$(PYTHON) -c "import seaborn; print('✓ seaborn')"
	@$(PYTHON) -c "import jinja2; print('✓ jinja2')"
	@$(PYTHON) -c "import numpy; print('✓ numpy')"
	@echo "$(GREEN)✓$(NC) Все зависимости установлены корректно"

## status: Показать статус проекта (какие файлы созданы)
status:
	@echo "$(BLUE)Статус проекта:$(NC)"
	@echo ""
	@if [ -d $(VENV) ]; then echo "$(GREEN)✓$(NC) Virtualenv: $(VENV)"; else echo "$(RED)✗$(NC) Virtualenv не создан"; fi
	@if [ -f $(CSV_2019_2022) ]; then echo "$(GREEN)✓$(NC) Данные 2019-2022: $(CSV_2019_2022)"; else echo "$(RED)✗$(NC) $(CSV_2019_2022) не найден"; fi
	@if [ -f $(CSV_2022_2025) ]; then echo "$(GREEN)✓$(NC) Данные 2022-2025: $(CSV_2022_2025)"; else echo "$(RED)✗$(NC) $(CSV_2022_2025) не найден"; fi
	@if [ -f $(METRICS_CSV) ]; then echo "$(GREEN)✓$(NC) Метрики: $(METRICS_CSV)"; else echo "$(RED)✗$(NC) $(METRICS_CSV) не найден"; fi
	@if [ -d figures ]; then echo "$(GREEN)✓$(NC) Графики: figures/"; else echo "$(RED)✗$(NC) Папка figures/ не создана"; fi
	@if [ -f $(REPORT_HTML) ]; then echo "$(GREEN)✓$(NC) Отчет: $(REPORT_HTML)"; else echo "$(RED)✗$(NC) $(REPORT_HTML) не создан"; fi
	@echo ""

## open: Открыть HTML отчет в браузере
open:
	@if [ -f $(REPORT_HTML) ]; then \
		echo "$(BLUE)Открытие отчета в браузере...$(NC)"; \
		if command -v xdg-open > /dev/null; then xdg-open $(REPORT_HTML); \
		elif command -v open > /dev/null; then open $(REPORT_HTML); \
		else echo "$(YELLOW)Откройте вручную:$(NC) $(REPORT_HTML)"; fi \
	else \
		echo "$(RED)✗ Отчет не найден.$(NC) Запустите: make report"; \
	fi
