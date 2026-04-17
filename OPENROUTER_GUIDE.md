# Быстрый старт с OpenRouter

OpenRouter - это единый API для доступа к множеству открытых LLM моделей.

## Преимущества OpenRouter

- ✅ Нет VPN для доступа (работает из РФ)
- ✅ Есть бесплатные модели ([модель]:free)
- ✅ OpenAI-совместимый API
- ✅ Не нужна регистрация на иностранных сервисах

## Установка

```bash
# Установите RusAdmin
pip install -e .

# Или если уже установлен
ra setup openrouter
```

## Первоначальная настройка

### 1. Получите API ключ

1. Перейдите на https://openrouter.ai/keys
2. Зарегистрируйтесь через email или GitHub
3. Создайте ключ API
4. Скопируйте ключ (начинается с `sk-or-v1-...`)

### 2. Настройте RusAdmin

**Вариант A: Интерактивная настройка**
```bash
ra setup openrouter
```

**Вариант B: Ручная настройка**

Создайте файл `~/.rusadmin.yaml` (Windows) или `~/.config/rusadmin/config.yaml` (Linux):

```yaml
provider: openrouter
api_key: sk-or-v1-your-key-here
model: google/gemma-2-9b-it:free

# Опционально: настройки по умолчанию
defaults:
  os: astra
  db: postgrespro
  cloud: yandex
  crypto: cryptopro
  web: nginx
```

### 3. Проверьте работу

```bash
# Тест подключения
ra test

# Запрос
ra ask "проверить память Linux"

# Интерактивный режим
ra chat
```

## Рекомендуемые бесплатные модели

| Модель | Описание |
|--------|----------|
| `google/gemma-2-9b-it:free` | Быстрая, лёгкая для базовых задач |
| `qwen/qwen-2.5-coder-32b-instruct:free` | Отлично пишет код и скрипты |
| `microsoft/phi-3-mini-4k-instruct:free` | Сбалансированная модель |
| `mistralai/mistral-7b-instruct:free` | Хорошо следует инструкциям |

Посмотреть все модели:
```bash
ra models openrouter
```

## Примеры использования

```bash
# Интерактивный режим (TUI по умолчанию)
ra

# Настройка PostgreSQL
ra ask "оптимизировать PostgreSQL для 32GB RAM"

# Astra Linux
ra ask "отключить ЗПС и МРД в Astra Linux"

# КриптоПро
ra ask "проверить сертификат ГОСТ"

# Сохранить результат
ra ask "скрипт бэкапа БД" --output backup.sh
```

## Решение проблем

### Ошибка 401: Unauthorized
- Проверьте API ключ
- Попробуйте создать новый ключ

### Ошибка 402: Payment Required
- Модель `:free` достигла лимита
- Попробуйте другую бесплатную модель:
  ```yaml
  model: microsoft/phi-3-mini-4k-instruct:free
  ```

### Ошибка 429: Rate Limited
- Слишком много запросов
- Подождите 1-2 минуты
- Или попробуйте более быструю модель

## Переключение между провайдерами

```bash
# Переключиться на OpenRouter
ra setup openrouter

# Или отредактируйте конфиг
ra config --edit

# Посмотреть текущий конфиг
ra config --show
```

## Сравнение с другими провайдерами

| Провайдер | Требует VPN | $$$ | Скорость | Качество |
|-------------|-------------|-----|----------|----------|
| OpenRouter | Нет | Бесплатно | Средняя | Xорошое |
| YandexGPT | Нет | Платно | Быстрая | Отличное |
| GigaChat | Нет | Платно | Быстрая | Отличное |
| Ollama (локально) | Нет | Бесплатно | Зависит от железа | Среднее |

## Полезные ссылки

- https://openrouter.ai/docs - Документация
- https://openrouter.ai/models - Список всех моделей
- https://openrouter.ai/keys - Управление ключами
