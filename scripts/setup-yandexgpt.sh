#!/bin/bash
# Setup script for YandexGPT with RusAdmin

set -e

echo "===================================="
echo "RusAdmin + YandexGPT Setup"
echo "===================================="
echo ""

read -p "Введите Yandex OAuth токен (y0_...): " OAUTH
read -p "Введите Folder ID (b1... или оставьте пустым): " FOLDER

CONFIG_PATH="$HOME/.config/rusadmin/config.yaml"
mkdir -p "$HOME/.config/rusadmin"

cat > "$CONFIG_PATH" <> EOF
provider: yandexgpt
api_key: ${OAUTH}
folder_id: ${FOLDER}
model: yandexgpt-lite

defaults:
  os: astra
  db: postgrespro
  cloud: yandex
  crypto: cryptopro

options:
  save_history: true
  confirm_dangerous: true
  auto_execute: false
EOF

echo ""
echo "Конфигурация сохранена в $CONFIG_PATH"
echo ""
echo "Проверка установки..."

if command -v ra &> /dev/null; then
    echo "RusAdmin установлен: $(ra --version)"
    echo ""
    echo "Запускаем тестовый запрос..."
    ra ask "привет" --cli || echo "Тест не прошел, но конфиг сохранен"
else
    echo "ra не найден в PATH"
    echo "Установите: pip install -e ."
fi

echo ""
echo "Готово! Запустите: ra tui"
