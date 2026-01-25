PY := python3

.PHONY: all install run open clean package help

all: help

help:
	@echo "📋 Доступные команды:"
	@echo "  make install   - Установить зависимости"
	@echo "  make run       - Полный цикл анализа (загрузка → анализ → отчёт)"
	@echo "  make open      - Открыть HTML отчёт"
	@echo "  make package   - Создать архив для отправки"
	@echo "  make clean     - Удалить результаты"

install:
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -r requirements.txt

run:
	@echo "🚀 Запуск полного цикла анализа..."
	$(PY) extended_pipeline.py --config config.yaml
	@echo ""
	@echo "✅ Анализ завершён! Откройте отчёт:"
	@echo "   make open"

open:
	@if [ -f results/report.html ]; then \
		echo "📖 Открываем отчёт..."; \
		if command -v open >/dev/null 2>&1; then \
			open results/report.html; \
		elif command -v xdg-open >/dev/null 2>&1; then \
			xdg-open results/report.html; \
		else \
			echo "Откройте вручную: results/report.html"; \
		fi \
	else \
		echo "❌ Отчёт не найден. Запустите: make run"; \
	fi

package:
	@echo "📦 Создание архива..."
	$(PY) extended_pipeline.py --config config.yaml --package
	@echo "✅ Архив готов для отправки!"

clean:
	@echo "🧹 Очистка..."
	rm -rf results cache submission_*.zip
	@echo "✅ Очищено"
