# Настройка YandexGPT для RusAdmin

YandexGPT — более стабильный выбор по сравнению с GigaChat, особенно для работы через OAuth.

## Быстрый старт

### 1. Получите OAuth токен

```bash
# Перейдите по ссылке и авторизуйтесь:
https://oauth.yandex.ru/authorize?response_type=token&client_id=1c08aeebf34d47b39448267a50d3d28e

# Или используйте yc CLI:
yc iam create-token
```

### 2. Получите Folder ID

```bash
# Через консоль Yandex Cloud
yc config get folder-id

# Или из URL в веб-интерфейсе:
# cloud.yandex.ru/folders/<ваш-folder-id>
```

### 3. Создайте конфиг

```yaml
# ~/.config/rusadmin/config.yaml
provider: yandexgpt
api_key: y0_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx  # OAuth токен
folder_id: b1xxxxxxxxxxxxxxxxxxxx  # Folder ID обязателен
model: yandexgpt-lite  # или yandexgpt для pro версии

# Российская специфика по умолчанию
defaults:
  os: astra
  db: postgrespro
  cloud: yandex
  crypto: cryptopro
```

### 4. Проверьте работу

```bash
ra ask "покажи как настроить nginx на Astra Linux"
# или
ra tui
```

## Получение IAM токена вручную (опционально)

Если хотите использовать IAM вместо OAuth:

```bash
# Получить IAM через OAuth
curl -X POST \
  https://iam.api.cloud.yandex.net/iam/v1/tokens \
  -H 'Content-Type: application/json' \
  -d '{
    "yandexPassportOauthToken": "<ваш-oauth>"
  }'

# В ответе получите:
# {
#   "iamToken": "t1.xxxxxxxxxxxxxxxxxxxxxxx",
#   "expiresAt": "2024-01-15T12:00:00Z"
# }
```

IAM токен можно использовать напрямую (укажите в `api_key` вместо OAuth).

## Разрешения в Yandex Cloud

Для работы с API нужны права:
- `ai.languageModels.user` — использование YandexGPT
- `ai.languageModels.owner` — управление моделями

Назначить можно в IAM консоли Yandex Cloud.

## Модели

| Модель | Описание | Стоимость |
|--------|----------|-----------|
| `yandexgpt-lite` | Лёгкая, быстрая, дешёвая | Низкая |
| `yandexgpt` | Полная версия, лучше следует инструкциям | Средняя |
| `llama-lite` | Модель на базе Llama | Низкая |
| `llama` | Llama 70B | Выше |

Рекомендация для сисадминских задач: `yandexgpt-lite` — хороший баланс.

## Отладка

При ошибках включите verbose режим:

```bash
ra -v tui
```

Проверьте, что токен получен:
```bash
# Должен вернуть IAM токен
curl -X POST https://iam.api.cloud.yandex.net/iam/v1/tokens \
  -d '{"yandexPassportOauthToken": "<ваш-oauth>"}'
```

## Альтернатива: OpenRouter

Если Yandex не работает, можно использовать OpenRouter с российскими моделями:

```yaml
provider: openrouter
api_key: ваш-openrouter-key
model: yandexgpt/yandexgpt-lite
base_url: https://openrouter.ai/api/v1
```

(требуется реализация провайдера)
