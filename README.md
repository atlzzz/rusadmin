# RusAdmin 🇷🇺

CLI-агент для системных администраторов с российской спецификой.

Аналог [scripy.dev](https://scripy.dev/), но адаптирован под российские реалии:
- Astra Linux, РОСА, ALT Linux
- PostgresPro, ClickHouse
- Yandex Cloud, VK Cloud, Selectel
- КриптоПро, ViPNet, JaCarta
- ФЗ-152, ГОСТы, ФСТЭК/ФСБ

## Возможности

- 🔧 **Генерация команд** для bash/PowerShell с учётом российских ОС
- 📜 **Создание скриптов** автоматизации (Python, Bash, PowerShell)
- 🔐 **Помощь с ЭЦП** и настройкой КриптоПро
- ☁️ **Работа с облаками** РФ через CLI
- 🛡️ **Аудит безопасности** по требованиям регуляторов
- 🤖 **Qwen-агент**: интеллектуальное выполнение задач с инструментами (Thought → Action → Observation)

## Установка

```bash
# Из исходников
git clone https://github.com/yourusername/rusadmin.git
cd rusadmin
pip install -e ".[dev]"

# Или через pip (когда будет опубликовано)
pip install rusadmin
```

## Использование

```bash
# Интерактивный режим
rusadmin

# Или сокращённо
ra

# Конкретный запрос
rusadmin ask "настроить nginx на Astra Linux с поддержкой ГОСТ"

# Пакетный режим
rusadmin ask "создать systemd сервис" --output script.sh
```

## Конфигурация

Файл конфигурации: `~/.rusadmin.yaml` (Windows) или `~/.config/rusadmin/config.yaml` (Linux/Mac)

### OpenRouter (рекомендуется для начала - бесплатные модели)

```yaml
provider: openrouter
api_key: sk-or-v1-xxxxxxxxxxxxxxxxxxxxxxxx  # Получить на https://openrouter.ai/keys
model: google/gemma-2-9b-it:free           # Или qwen/qwen-2.5-coder-32b-instruct:free

defaults:
  os: astra
  db: postgrespro
  cloud: yandex
  crypto: cryptopro
```

[Подробнее об OpenRouter](OPENROUTER_GUIDE.md)

### YandexGPT

```yaml
provider: yandexgpt
api_key: y0_xxxxxxxxxxxxxxxxxxxxxxxxxxxxx  # OAuth токен
folder_id: b1xxxxxxxxxxxxxxxxxxxx          # Обязательно!
model: yandexgpt-lite

defaults:
  os: astra
  db: postgrespro
  cloud: yandex
  crypto: cryptopro
```

Получить OAuth: https://oauth.yandex.ru/authorize?response_type=token&client_id=1c08aeebf34d47b39448267a50d3d28e

Folder ID: `yc config get folder-id` или из URL в Yandex Cloud Console.

Подробнее: см. [docs/YANDEXGPT_SETUP.md](docs/YANDEXGPT_SETUP.md)

### GigaChat

```yaml
provider: gigachat
api_key: your-key-here
model: GigaChat-Pro

defaults:
  os: astra
  db: postgrespro
  cloud: yandex
  crypto: cryptopro
```

## Примеры использования

```bash
# Настройка Astra Linux
ra "отключить режим замкнутой программной среды"

# КриптоПро
ra "проверить установленные сертификаты"
ra "подписать PDF с помощью КриптоПро"

# Yandex Cloud
ra "создать ВМ в Yandex Cloud с метаданными"
ra "настроить бакет S3 с публичным доступом"

# Безопасность
ra "проверить соответствие ФЗ-152"
ra "настроить auditd для логирования"

# 🤖 Qwen-агент (новый!)
ra agent "проверить систему и установить nginx"
ra agent --chat  # Интерактивный режим
ra ask "проверить КриптоПро" --agent  # Агентный режим в ask
```

## Поддерживаемые провайдеры LLM

| Провайдер | Доступность | Модели | Требования |
|-----------|-------------|--------|------------|
| **OpenRouter** | ✅ Работает из РФ | gemma-2, qwen-2.5, mistral... | API ключ (бесплатные модели) |
| GigaChat | ✅ Работает из РФ | GigaChat-Pro, GigaChat | API ключ |
| YandexGPT | ✅ Работает из РФ | YandexGPT-Lite, Pro | OAuth токен + Folder ID |
| Ollama | ✅ Локально | Любые huggingface | Установленный Ollama |
| OpenAI | ⚠️ Нужен VPN | GPT-4, GPT-4o | API ключ + VPN |

### Рекомендации

**Для начала работы** (сейчас): выберите OpenRouter с бесплатной моделью
```bash
ra setup openrouter
```

**Для работы из РФ**: OpenRouter — лучший выбор (нет VPN, есть free tier)

[Подробнее об OpenRouter →](OPENROUTER_GUIDE.md)

---

MIT
