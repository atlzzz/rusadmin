#!/bin/bash
set -e

echo "Установка RusAdmin..."

# Проверяем Python
python3 --version || python --version

# Устанавливаем в editable режиме
pip3 install -e ".[dev]" || pip install -e ".[dev]"

echo ""
echo "Установка завершена!"
echo "Запустите 'rusadmin --help' или 'ra --help' для справки"
echo ""
echo "Для начала работы:"
echo "  1. Создайте ~/.config/rusadmin/config.yaml"
echo "  2. Укажите API ключ для выбранного провайдера (GigaChat/YandexGPT)"
echo "  3. Запустите: ra chat"
