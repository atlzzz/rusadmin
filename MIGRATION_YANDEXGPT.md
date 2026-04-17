# RusAdmin + YandexGPT

## ⚡ Быстрый старт

```bash
# 1. Настройка (вручную или через setup)
ra setup yandexgpt

# 2. Или создайте конфиг вручную:
cat > ~/.config/rusadmin/config.yaml << 'EOF'
provider: yandexgpt
api_key: y0_xxxxxxxxxxxxxxxxxxxx
folder_id: b1xxxxxxxxxxxxxx
model: yandexgpt-lite
EOF

# 3. Запуск TUI
ra tui
```

## Получение данных для Yandex

1. **OAuth токен:**
   ```bash
   # Перейдите по ссылке
   https://oauth.yandex.ru/authorize?response_type=token&client_id=1c08aeebf34d47b39448267a50d3d28e
   ```

2. **Folder ID:**
   ```bash
   yc config get folder-id
   # или из URL: cloud.yandex.ru/folders/ID
   ```

## Что изменилось

| Было (GigaChat) | Стало (YandexGPT) |
|----------------|-------------------|
| Нестабильное подключение | Стабильное API |
| OAuth через web | OAuth через ссылку |
| Проблемы с SSL | Нет проблем |
| `GigaChat-Prod` по умолчанию | `yandexgpt-lite` по умолчанию |

## Команды

- `ra setup yandexgpt` — интерактивная настройка
- `ra setup gigachat` — для GigaChat (если всё же нужен)
- `ra setup ollama` — для локальных моделей

## Преимущества YandexGPT

- ✅ Работает стабильнее
- ✅ Предсказуемая лицензия (не требует СКЗИ)
- ✅ Русский язык лучше чем OpenAI
- ✅ Интеграция с Yandex Cloud
- ⚠️ Требует Folder ID
- ⚠️ Нужно обновлять OAuth (IAM выдаётся автоматом)

## Отладка

При ошибках добавьте `-v`:
```bash
ra -v ask "тест"
```

## Файлы документации

- `docs/YANDEXGPT_SETUP.md` — подробное руководство
- `scripts/setup-yandexgpt.sh` — скрипт для Linux/Mac
- `scripts/setup-yandexgpt.bat` — скрипт для Windows
