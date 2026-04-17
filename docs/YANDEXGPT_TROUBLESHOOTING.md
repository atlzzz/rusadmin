# Решение проблем с YandexGPT

## Ошибка 403 Permission denied

Это самая частая ошибка. IAM токен получен, но у него нет прав на использование YandexGPT.

### Решение

#### Шаг 1: Откройте Yandex Cloud Console

```
https://console.cloud.yandex.ru/
```

#### Шаг 2: Проверьте Folder ID

В конфиге должен быть folder_id от вашего облака:

```bash
# Получите ID
yc config get folder-id

# Или из URL в консоли:
# console.yandex.cloud/folders/b1xxxxxxxxxx
```

#### Шаг 3: Добавьте роль

1. Перейдите в **IAM и администрирование** → **Пользователи и роли**
2. Найдите свой аккаунт (email)
3. Нажмите **Добавить роль**
4. Выберите одну из:
   - `ai.languageModels.user` — использование моделей
   - `ai.languageModels.owner` — полный доступ
   - `editor` — если нет специфичной роли

#### Шаг 4: Проверьте через CLI (опционально)

```bash
yc iam list-user-roles
# Должна быть роль ai.languageModels.user

yc iam create-token
# Должен вернуть токен без ошибок
```

#### Альтернатива: Сервисный аккаунт

Если используете личный аккаунт, можно создать сервисный аккаунт:

```bash
yc iam service-account create --name rusadmin-sa
yc resource-manager folder add-access-binding --id <folder-id> \
  --subject serviceAccount:$(yc iam service-account get --name rusadmin-sa --format json | jq -r .id) \
  --role ai.languageModels.user
yc iam key create --service-account-name rusadmin-sa --output key.json
```

И используйте IAM из `key.json` вместо OAuth.

---

## Ошибка 400 Bad Request

См. [ниже](#более-редкие-ошибки)

---

## Проверка через скрипт

```bash
python scripts/test_yandex_token.py
```

## Рабочий пример конфига

```yaml
provider: yandexgpt
api_key: y0_AgAAAABxxxxxxxxx  # OAuth с доступом к облаку
folder_id: b1xxxxxxxxxxxxxxx  # Folder с ролью ai.languageModels.user
model: yandexgpt-lite

defaults:
  os: astra
  db: postgrespro
  cloud: yandex
  crypto: cryptopro
```

## Более редкие ошибки

### Ошибка 400 - field modelUri

**Ошибка:**
```
HTTP 400: field modelUri: should start with gpt://
```

**Решение:** Добавьте folder_id в конфиг.

### Ошибка 400 - no route to model

**Ошибка:**
```
HTTP 400: no route to model yandexgpt-lite
```

**Решение:** Укажите существующую модель: `yandexgpt-lite` или `yandexgpt`.

### Ошибка 400 - billing required

**Ошибка:**
```
HTTP 400: billing account required
```

**Решение:** В облаке должен быть платёжный аккаунт (даже для free tier).

### Ошибка 429 - Quota exceeded

**Ошибка:**
```
HTTP 429: rate limit exceeded
```

**Решение:** Слишком много запросов. Подождите или увеличьте квоту.

---

## Отладка

Включите подробный вывод:

```bash
ra -v ask "тестовый запрос"
ra -v test
```

## Альтернативы

Если Yandex не работает:

1. **Ollama** — локальная модель
2. **GigaChat** — если есть доступ через Сбер
