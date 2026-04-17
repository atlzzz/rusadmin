"""Основной интерфейс командной строки RusAdmin."""

import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.prompt import Confirm, Prompt
from rich.syntax import Syntax

from rusadmin.core import get_config, RusAdminConfig
from rusadmin.core.session import Session
from rusadmin.providers.factory import create_provider

app = typer.Typer(
    name="rusadmin",
    help="CLI-агент для сисадминов с российской спецификой",
    rich_markup_mode="rich",
)
console = Console()


@app.callback(invoke_without_command=True)
def main_callback(
    ctx: typer.Context,
    config_file: Optional[Path] = typer.Option(
        None, "--config", "-c", help="Путь к файлу конфигурации"
    ),
    provider: Optional[str] = typer.Option(
        None, "--provider", "-p", help="Провайдер LLM (gigachat, yandexgpt, openrouter, ollama)"
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Подробный вывод"),
    tui: bool = typer.Option(True, "--tui/--cli", help="Запустить TUI режим по умолчанию"),
):
    """RusAdmin - ваш помощник в российской IT-инфраструктуре."""
    global config
    try:
        config = get_config(config_file)
        if provider:
            config.provider = provider
        if verbose:
            config.verbose = True
    except Exception as e:
        console.print(f"[red]Ошибка загрузки конфигурации: {e}[/red]")
        raise typer.Exit(1)
    
    # Если команда не указана и включен TUI, запускаем его
    if ctx.invoked_subcommand is None and tui:
        run_tui_ui()
        raise typer.Exit()


@app.command()
def ask(
    query: str = typer.Argument(..., help="Ваш запрос на русском языке"),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o", help="Сохранить ответ в файл"
    ),
    execute: bool = typer.Option(
        False, "--execute", "-e", help="Выполнить сгенерированную команду"
    ),
    explain: bool = typer.Option(
        False, "--explain", "-x", help="Подробное объяснение команды"
    ),
    agent_mode: bool = typer.Option(
        False, "--agent", "-a", help="Использовать Qwen-агент (Thought → Action → Answer)"
    ),
):
    """Задать вопрос и получить команду/скрипт.
    
    В режиме агента (--agent) может проверять систему, читать/записывать файлы,
    выполнять команды и анализировать результат.
    """
    session = Session(config)
    llm_provider = create_provider(config)

    if agent_mode:
        # Режим агента
        from rusadmin.agent import QwenAgent, create_default_tools
        
        tools = create_default_tools()
        
        console.print(Panel(
            f"[bold cyan]Запрос:[/bold cyan] {query}\n"
            f"[dim]Режим: Qwen-агент с {len(tools)} инструментами[/]",
            title="🤖 Агентный режим",
            border_style="cyan"
        ))
        
        agent = QwenAgent(
            llm_provider=llm_provider,
            tools=tools,
            max_iterations=10,
            verbose=False,
            context=session.context,
        )
        
        with console.status("[dim]Агент работает...[/]", spinner="dots"):
            result = agent.run(query)
        
        # Сохраняем в историю
        session.add_interaction(query, result.to_dict())
        
        if output and result.success:
            _save_to_file({"explanation": result.answer, "command": None, "code": None}, output)
    else:
        # Обычный режим
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
            transient=True,
        ) as progress:
            task_progress = progress.add_task("Генерация ответа...", total=None)

            try:
                result = llm_provider.generate(query, session.context)
                progress.update(task_progress, completed=True)
            except Exception as e:
                console.print(f"[red]Ошибка генерации: {e}[/red]")
                raise typer.Exit(1)

        # Отображаем результат
        _display_result(result, query)

        # Сохраняем в файл если нужно
        if output:
            _save_to_file(result, output)

        # Выполняем если запрошено
        if execute and result.get("command"):
            _execute_command(result["command"])

        # Сохраняем в историю
        session.add_interaction(query, result)


def _display_result(result: dict, query: str):
    """Отобразить результат в красивом формате."""
    # Основной ответ
    if result.get("explanation"):
        console.print(Panel(
            result["explanation"],
            title="📝 Объяснение",
            border_style="blue"
        ))
    
    # Команда
    if result.get("command"):
        console.print(Panel(
            Syntax(result["command"], "bash", theme="monokai"),
            title="⚡ Команда",
            border_style="green"
        ))
    
    # Код/скрипт
    if result.get("code"):
        lang = result.get("language", "python")
        console.print(Panel(
            Syntax(result["code"], lang, theme="monokai"),
            title=f"💻 {lang.title()} код",
            border_style="yellow"
        ))
    
    # Предупреждения по безопасности
    if result.get("warnings"):
        console.print(Panel(
            "\n".join(f"⚠️  {w}" for w in result["warnings"]),
            title="🛡️ Внимание",
            border_style="red"
        ))


def _save_to_file(result: dict, path: Path):
    """Сохранить результат в файл."""
    content = result.get("command") or result.get("code", "")
    if content:
        path.write_text(content, encoding="utf-8")
        console.print(f"[green]✓ Сохранено в {path}[/green]")


def _execute_command(command: str):
    """Выполнить команду с подтверждением."""
    if not Confirm.ask("Выполнить эту команду?"):
        return
    
    console.print("[dim]Выполнение...[/dim]")
    import subprocess
    try:
        result = subprocess.run(command, shell=True, capture_output=True, text=True)
        if result.stdout:
            console.print(result.stdout)
        if result.stderr:
            console.print(f"[red]{result.stderr}[/red]")
        if result.returncode == 0:
            console.print("[green]✓ Выполнено успешно[/green]")
        else:
            console.print(f"[red]✗ Код возврата: {result.returncode}[/red]")
    except Exception as e:
        console.print(f"[red]Ошибка выполнения: {e}[/red]")


@app.command()
def chat():
    """Интерактивный чат-режим."""
    session = Session(config)
    llm_provider = create_provider(config)
    
    console.print(Panel.fit(
        "[bold green]RusAdmin[/bold green] - ваш помощник по системному администрированию\n"
        "[dim]Специфика: Astra, РОСА, PostgresPro, КриптоПро, Yandex Cloud[/dim]\n"
        "Напишите 'exit' или 'quit' для выхода",
        title="🇷🇺 Добро пожаловать",
    ))
    
    while True:
        try:
            query = Prompt.ask("\n[bold blue]Вы[/bold blue]")
            if query.lower() in ("exit", "quit", "выход"):
                break
            
            with console.status("[dim]Думаю...[/dim]", spinner="dots"):
                result = llm_provider.generate(query, session.context)
            
            _display_result(result, query)
            session.add_interaction(query, result)
            
        except KeyboardInterrupt:
            console.print("\n[yellow]Прервано[/yellow]")
            break
        except Exception as e:
            console.print(f"[red]Ошибка: {e}[/red]")
    
    console.print("[dim]До свидания! 👋[/dim]")


@app.command()
def config(
    edit: bool = typer.Option(False, "--edit", "-e", help="Открыть конфиг для редактирования"),
    show: bool = typer.Option(False, "--show", "-s", help="Показать текущую конфигурацию"),
):
    """Управление конфигурацией."""
    if show:
        config_obj = get_config()
        console.print(config_obj.model_dump_json(indent=2))
    elif edit:
        config_path = Path.home() / ".config" / "rusadmin" / "config.yaml"
        config_path.parent.mkdir(parents=True, exist_ok=True)
        if not config_path.exists():
            config_path.write_text(_default_config())
        
        editor = os.environ.get("EDITOR", "notepad" if sys.platform == "win32" else "nano")
        os.system(f"{editor} {config_path}")
    else:
        console.print("Используйте --show или --edit")


@app.command()
def history(
    limit: int = typer.Option(10, "--limit", "-n", help="Количество записей"),
    clear: bool = typer.Option(False, "--clear", "-c", help="Очистить историю"),
):
    """Просмотр истории запросов."""
    from rusadmin.core.history import get_history
    
    if clear:
        if Confirm.ask("Очистить всю историю?"):
            get_history().clear()
            console.print("[green]История очищена[/green]")
        return
    
    entries = get_history().get_recent(limit)
    if not entries:
        console.print("[dim]История пуста[/dim]")
        return
    
    from rich.table import Table
    table = Table(title="История запросов")
    table.add_column("#", style="dim", width=4)
    table.add_column("Время", style="cyan", width=16)
    table.add_column("Запрос", style="green")
    table.add_column("Тип", style="yellow")
    
    for i, entry in enumerate(entries, 1):
        table.add_row(
            str(i),
            entry.timestamp.strftime("%H:%M"),
            entry.query[:50] + "..." if len(entry.query) > 50 else entry.query,
            entry.result_type
        )
    
    console.print(table)


def _default_config() -> str:
    """Шаблон конфигурации по умолчанию."""
    return '''# RusAdmin конфигурация

# Провайдер LLM: gigachat, yandexgpt, openrouter, ollama
# openrouter - лучший выбор для открытых моделей (есть бесплатные!)
provider: openrouter

# Для OpenRouter получите ключ на https://openrouter.ai/keys
# Рекомендуемые бесплатные модели:
# - google/gemma-2-9b-it:free (быстрая, лёгкая)
# - qwen/qwen-2.5-coder-32b-instruct:free (хорошо пишет код)
# - microsoft/phi-3-mini-4k-instruct:free (сбалансированная)

# API ключ (можно задать через переменную окружения RUSADMIN_API_KEY)
api_key: 

# Модель
model: GigaChat-Pro

# Базовые URL (опционально)
# base_url: https://gigachat.devices.sberbank.ru/api/v1

# Российская специфика по умолчанию
defaults:
  # ОС: astra, rosa, alt, redos
  os: astra
  # СУБД: postgrespro, clickhouse
  db: postgrespro
  # Облако: yandex, vk, selectel
  cloud: yandex
  # Криптография: cryptopro, vipnet, jacarta
  crypto: cryptopro
  # Веб-сервер: nginx, apache
  web: nginx

# Дополнительные настройки
options:
  auto_execute: false
  confirm_dangerous: true
  save_history: true
'''


@app.command()
def test(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Подробный вывод"),
):
    """Проверить подключение к API."""
    from rich.table import Table
    
    console.print(Panel.fit(
        "[bold green]Диагностика подключения[/bold green]",
        border_style="green"
    ))
    
    # Проверка конфига
    cfg = get_config()
    
    table = Table(title="Конфигурация")
    table.add_column("Параметр", style="cyan")
    table.add_column("Значение", style="green")
    
    table.add_row("Провайдер", cfg.provider)
    table.add_row("Модель", cfg.model)
    table.add_row("API Key", "✓ Установлен" if cfg.api_key else "✗ Не установлен")
    
    if cfg.provider == "yandexgpt":
        table.add_row("Folder ID", cfg.folder_id or "✗ Не установлен")
    
    if cfg.provider == "openrouter":
        table.add_row("Модель тип", "бесплатная" if ":free" in cfg.model else "платная")
    
    if cfg.base_url:
        table.add_row("Base URL", cfg.base_url)
    
    console.print(table)
    
    if not cfg.api_key:
        console.print("\n[red]Ошибка: API ключ не настроен[/red]")
        console.print(f"[dim]Запустите: ra setup {cfg.provider}[/dim]")
        raise typer.Exit(1)
    
    # Тестовый запрос
    console.print("\n[yellow]Тестирование API...[/yellow]")
    
    try:
        provider = create_provider(cfg)
        
        # Тестовый запрос
        test_query = "какая версия ядра Linux"
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
            transient=True,
        ) as progress:
            task = progress.add_task("Запрос к API...", total=None)
            result = provider.generate(test_query, {})
            progress.update(task, completed=True)
        
        console.print("\n[green]✓ Подключение успешно![/green]")
        
        if verbose:
            console.print("\n[dim]Ответ API:[/dim]")
            console.print(Panel(result.get("explanation", "Нет текста")[:300], border_style="dim"))
        
    except Exception as e:
        console.print(f"\n[red]✗ Ошибка подключения: {e}[/red]")
        
        # Подсказки по исправлению для разных провайдеров
        if "OAuth" in str(e):
            console.print("\n[yellow]Подсказка:[/yellow]")
            console.print("Получите OAuth: https://oauth.yandex.ru/...")
            
        if "OpenRouter" in str(e) or "openrouter" in cfg.provider.lower():
            console.print("\n[yellow]Для OpenRouter:[/yellow]")
            if "402" in str(e):
                console.print("• Модель :free достигла лимита")
                console.print("• Попробуйте другую бесплатную модель:")
                console.print("  - google/gemma-2-9b-it:free")
                console.print("  - microsoft/phi-3-mini-4k-instruct:free")
                console.print("  - meta-llama/llama-3.2-3b-instruct:free")
            elif "401" in str(e):
                console.print("• Проверьте API ключ: https://openrouter.ai/keys")
                console.print("• Создайте новый ключ, если текущий не работает")
            elif "402" in str(e):
                console.print("• Endpoint: https://openrouter.ai/api/v1/chat/completions")
                console.print("• Используйте: --provider openrouter")
            else:
                console.print("• Получите ключ: https://openrouter.ai/keys")
                console.print("• Пробуйте модель: google/gemma-2-9b-it:free")
        
        if "400" in str(e) or "Invalid" in str(e):
            console.print("\n[yellow]Возможные причины:[/yellow]")
            console.print("• Неверный folder_id — проверьте yc config get folder-id")
            console.print("• Недостаточно прав — добавьте ai.languageModels.user")
            console.print("• Неверная модель — попробуйте yandexgpt-lite")
            
        if "403" in str(e) or "Forbidden" in str(e):
            console.print("\n[yellow]Проблема с правами доступа[/yellow]")
            console.print("Добавьте роль в Yandex Cloud Console:")
            console.print("  IAM и администрирование → Пользователи и роли")
            console.print("  Найдите свой аккаунт → Добавить роль")
            console.print("  Выберите: [cyan]ai.languageModels.user[/cyan] или [cyan]ai.languageModels.owner[/cyan]")
            console.print("")
            console.print("Проверьте folder_id:")
            console.print(f"  Текущий: {cfg.folder_id}")
            console.print("  Должен принадлежать вашему облаку")
            console.print("")
            console.print("Ссылки:")
            console.print("  https://console.cloud.yandex.ru/iam")
        
        if "401" in str(e) or "Unauthorized" in str(e):
            console.print("\n[yellow]Проблема с авторизацией[/yellow]")
            console.print("• OAuth токен может быть истёк — получите новый:")
            console.print("  https://oauth.yandex.ru/authorize?response_type=token\u0026client_id=...")
            console.print("• Проверьте что folder_id принадлежит тому же пользователю")
            
        raise typer.Exit(1)


@app.command()
def fix(
    provider: str = typer.Argument("yandexgpt", help="Провайдер для исправления"),
):
    """Исправить распространённые проблемы."""
    from rich.markdown import Markdown
    
    cfg = get_config()
    
    if provider.lower() == "yandexgpt":
        console.print(Panel.fit(
            "[bold blue]Исправление YandexGPT[/bold blue]",
            border_style="blue"
        ))
        
        issues = []
        
        # Проверка 1: folder_id
        if not cfg.folder_id:
            issues.append("❌ Не указан folder_id")
            console.print("\n[red]folder_id отсутствует![/red]")
            console.print("Добавьте в конфиг:")
            console.print("  folder_id: b1xxxxxxxxxxxx")
            console.print("Получить: yc config get folder-id")
        else:
            console.print(f"✅ Folder ID: {cfg.folder_id}")
        
        # Проверка 2: api_key
        if not cfg.api_key:
            issues.append("❌ Не указан api_key")
            console.print("\n[red]api_key отсутствует![/red]")
        else:
            console.print("✅ API Key установлен")
        
        # Проверка 3: тест соединения
        console.print("\n[yellow]Тестирование API...[/yellow]")
        try:
            prov = create_provider(cfg)
            result = prov.generate("hello", {})
            console.print("[green]✅ API работает![/green]")
        except RuntimeError as e:
            error = str(e)
            if "403" in error:
                issues.append("❌ Нет прав доступа (403)")
                console.print("\n[red]Ошибка 403: Нет прав доступа[/red]")
                console.print(Markdown("""
**Исправление:**
1. Откройте https://console.cloud.yandex.ru/iam
2. Найдите свой аккаунт
3. Добавьте роль: `ai.languageModels.user`
4. Подождите 1-2 минуты и повторите
                """))
            else:
                issues.append(f"❌ API ошибка: {error}")
                console.print(f"\n[red]Ошибка: {error}[/red]")
        except Exception as e:
            issues.append(f"❌ {e}")
            console.print(f"\n[red]Ошибка: {e}[/red]")
        
        # Итог
        console.print("\n" + "="*50)
        if not issues:
            console.print("[green]✅ Всё настроено корректно![/green]")
        else:
            console.print(f"[yellow]⚠️  Найдено проблем: {len(issues)}[/yellow]")
            for issue in issues:
                console.print(f"   {issue}")
    
    else:
        console.print(f"[red]Исправление для {provider} пока не реализовано[/red]")


@app.command()
def setup(
    provider: str = typer.Argument("yandexgpt", help="Провайдер для настройки"),
):
    """Интерактивная настройка провайдера."""
    from rich.panel import Panel
    from rich.prompt import Prompt, Confirm
    
    console.print(Panel.fit(
        f"[bold green]Настройка {provider}[/bold green]",
        border_style="green"
    ))
    
    if provider.lower() == "yandexgpt":
        console.print("\n[dim]Для получения OAuth токена:[/dim]")
        console.print("[link]https://oauth.yandex.ru/authorize?response_type=token\u0026client_id=1c08aeebf34d47b39448267a50d3d28e[/link]")
        console.print("[dim]Для получения Folder ID:[/dim]")
        console.print("[dim]  yc config get folder-id[/dim] или из URL в Yandex Cloud Console\n")
        
        oauth = Prompt.ask("Yandex OAuth токен", password=True)
        folder_id = Prompt.ask("Yandex Folder ID")
        model = Prompt.ask("Модель", default="yandexgpt-lite", 
                          choices=["yandexgpt-lite", "yandexgpt"])
        
        cfg = RusAdminConfig(
            provider="yandexgpt",
            api_key=oauth,
            folder_id=folder_id,
            model=model
        )
        
    elif provider.lower() == "gigachat":
        console.print("[dim]Получите API ключ в личном кабинете GigaChat[/dim]")
        api_key = Prompt.ask("GigaChat API Key", password=True)
        model = Prompt.ask("Модель", default="GigaChat-Pro",
                          choices=["GigaChat-Pro", "GigaChat"])
        
        cfg = RusAdminConfig(
            provider="gigachat",
            api_key=api_key,
            model=model
        )
        
    elif provider.lower() == "ollama":
        console.print("[dim]Убедитесь что Ollama запущена:[/dim] http://localhost:11434")
        model = Prompt.ask("Модель", default="llama2")
        
        cfg = RusAdminConfig(
            provider="ollama",
            model=model,
            base_url="http://localhost:11434"
        )
    elif provider.lower() == "openrouter":
        # Показываем список бесплатных моделей
        from rusadmin.providers.openrouter import list_free_models, list_recommended_models
        
        console.print("\n[cyan]Бесплатные модели:[/cyan]")
        from rich.table import Table
        table = Table(title="Бесплатные модели OpenRouter")
        table.add_column("Модель", style="green")
        table.add_column("Описание", style="cyan")
        
        for model, desc in list_free_models().items():
            table.add_row(model, desc)
        console.print(table)
        
        console.print("\n[dim]Рекомендую начать с: google/gemma-2-9b-it:free или qwen/qwen-2.5-coder-32b:free[/dim]")
        console.print("[link]https://openrouter.ai/keys[/link] - получить API ключ\n")
        
        api_key = Prompt.ask("OpenRouter API Key", password=True)
        model = Prompt.ask("Модель", default="qwen/qwen-2.5-coder-32b-instruct:free")
        
        cfg = RusAdminConfig(
            provider="openrouter",
            api_key=api_key,
            model=model
        )
    
    else:
        console.print(f"[red]Неизвестный провайдер: {provider}[/red]")
        console.print("[dim]Доступные: yandexgpt, gigachat, ollama, openrouter[/dim]")
        raise typer.Exit(1)
    
    # Сохраняем конфиг
    import os
    config_path = Path.home() / ".config" / "rusadmin" / "config.yaml"
    if os.name == 'nt':
        config_path = Path.home() / ".rusadmin.yaml"
    
    cfg.to_yaml(config_path)
    console.print(f"\n[green]✓ Конфигурация сохранена в {config_path}[/green]")
    console.print(f"[dim]Провайдер: {cfg.provider}[/dim]")
    console.print(f"[dim]Модель: {cfg.model}[/dim]")
    
    if Confirm.ask("\nПротестировать соединение?"):
        try:
            prov = create_provider(cfg)
            result = prov.generate("версия ядра Linux", {})
            console.print(f"[green]✓ Тест пройден. Ответ: {result.get('explanation', 'OK')[:100]}...[/green]")
        except Exception as e:
            console.print(f"[red]✗ Ошибка: {e}[/red]")


@app.command()
def models(
    provider: str = typer.Argument("openrouter", help="Провайдер (openrouter, ollama)"),
):
    """Показать доступные модели для провайдера."""
    from rich.table import Table
    
    if provider.lower() == "openrouter":
        from rusadmin.providers.openrouter import list_free_models, list_recommended_models
        
        console.print("\n[bold green]OpenRouter - Открытые модели[/bold green]")
        console.print("[dim]API: https://openrouter.ai/api/v1[/dim]")
        console.print("[link]https://openrouter.ai/keys[/link]\n")
        
        # Бесплатные модели
        table = Table(title="Бесплатные модели OpenRouter (:free)")
        table.add_column("Модель", style="cyan", width=50)
        table.add_column("Описание", style="green")
        
        for model, desc in list_free_models().items():
            table.add_row(model, desc)
        
        console.print(table)
        console.print("\n[yellow]Совет:[/yellow] Начните с qwen/qwen-2.5-coder-32b-instruct:free для кода")
        console.print("            или google/gemma-2-9b-it:free для скорости")
        
    elif provider.lower() == "ollama":
        console.print("\n[bold green]Ollama - Локальные модели[/bold green]")
        console.print("[dim]Требуется установленный Ollama: https://ollama.com[/dim]\n")
        
        # Пробуем получить список моделей
        try:
            import httpx
            response = httpx.get("http://localhost:11434/api/tags", timeout=5.0)
            if response.status_code == 200:
                models = response.json().get("models", [])
                if models:
                    table = Table(title="Установленные модели")
                    table.add_column("Название", style="green")
                    table.add_column("Размер", style="cyan")
                    
                    for m in models:
                        name = m.get("name", "unknown")
                        size = m.get("size", 0)
                        size_mb = size / (1024 * 1024) if size else 0
                        table.add_row(name, f"{size_mb:.1f} MB")
                    
                    console.print(table)
                else:
                    console.print("[yellow]Нет установленных моделей[/yellow]")
                    console.print("Установите: ollama pull llama3.2")
            else:
                console.print("[red]Ollama не отвечает[/red]")
        except Exception as e:
            console.print(f"[red]Ошибка подключения к Ollama: {e}[/red]")
            console.print("[dim]Убедитесь что ollama запущена: ollama serve[/dim]")
        
        console.print("\n[cyan]Популярные модели:[/cyan]")
        console.print("  • llama3.2 - Llama 3.2 от Meta (компактная)")
        console.print("  • qwen2.5 - Qwen 2.5 от Alibaba")
        console.print("  • codellama - Специализированная для кода")
        console.print("  • mistral - Mistral 7B (сбалансированная)")
        console.print("\n[dim]Установка: ollama pull <model>[/dim]")
        
    else:
        console.print(f"[red]Список моделей для {provider} недоступен[/red]")


@app.command()
def check(
    component: str = typer.Argument(
        None,
        help="Компонент для проверки (system, cryptopro, nginx, postgrespro, yandex_cloud, astra_linux)"
    ),
    all: bool = typer.Option(
        False, "--all", "-a",
        help="Проверить все компоненты"
    ),
    fix: bool = typer.Option(
        False, "--fix", "-f",
        help="Предложить исправления"
    ),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o",
        help="Сохранить отчёт в файл"
    ),
):
    """[bold cyan]🔍 Аудит системы:[/] проверка российской IT-инфраструктуры.
    
    Проверяет установку и конфигурацию компонентов:
    
    • КриптоПро, ViPNet, JaCarta
    • PostgresPro  
    • Yandex Cloud CLI
    • Nginx с ГОСТ
    • Astra Linux режимы
    
    [bold]Примеры:[/]
    
    [dim]# Проверить всё[/dim]
    
    ra check --all
    
    [dim]# Проверить только КриптоПро[/dim]
    
    ra check cryptopro
    
    [dim]# Сохранить отчёт[/dim]
    
    ra check --all --output audit.json
    """
    from rich.table import Table
    from rusadmin.agent.tools import AVAILABLE_CHECKERS, run_checks
    
    # Определяем что проверять
    if all:
        checkers = list(AVAILABLE_CHECKERS.keys())
    elif component:
        if component not in AVAILABLE_CHECKERS:
            console.print(f"[red]Неизвестный компонент: {component}[/red]")
            console.print(f"[dim]Доступные: {', '.join(AVAILABLE_CHECKERS.keys())}[/dim]")
            raise typer.Exit(1)
        checkers = [component]
    else:
        # По умолчанию - базовые проверки
        checkers = ["system", "cryptopro", "yandex_cloud", "postgrespro"]
    
    console.print(Panel(
        f"Проверка: {', '.join(checkers)}\n"
        f"Контекст: {config.defaults.os}",
        title="🔍 Аудит системы",
        border_style="cyan"
    ))
    
    # Выполняем проверки
    results = run_checks(checkers, config.defaults.model_dump())
    
    # Отображаем результаты
    table = Table(title="Результаты проверки")
    table.add_column("Компонент", style="cyan")
    table.add_column("Статус", style="green")
    table.add_column("Сообщение")
    table.add_column("Действие", style="yellow")
    
    issues_found = []
    for name, result in results.items():
        status_icon = "✅" if result.success else "⚠️"
        status_color = "green" if result.success else "red" if result.severity == "error" else "yellow"
        action = result.remediation or "-"
        
        table.add_row(
            name,
            f"[{status_color}]{status_icon}[/]",
            result.message,
            action
        )
        
        if not result.success and result.remediation:
            issues_found.append((name, result))
    
    console.print(table)
    
    # Предлагаем исправления
    if issues_found and fix:
        console.print("\n[bold yellow]🔧 Предлагаемые исправления:[/]")
        for name, result in issues_found:
            console.print(f"\n[cyan]{name}:[/]")
            console.print(f"  {result.remediation}")
            
            if Confirm.ask(f"Применить исправление для {name}?", default=False):
                console.print(f"[dim]Выполнение...[/dim]")
                # Здесь можно добавить автоисправление
    
    # Сохраняем отчёт если нужно
    if output:
        import json
        report = {
            "timestamp": str(datetime.now()),
            "checks": {
                name: {
                    "success": r.success,
                    "message": r.message,
                    "severity": r.severity,
                    "remediation": r.remediation,
                    "details": r.details,
                }
                for name, r in results.items()
            }
        }
        output.write_text(json.dumps(report, indent=2, ensure_ascii=False))
        console.print(f"[green]💾 Отчёт сохранён в {output}[/]")
    
    # Итог
    errors = sum(1 for r in results.values() if r.severity == "error")
    warnings = sum(1 for r in results.values() if r.severity == "warning")
    
    if errors > 0:
        console.print(f"\n[red]⚠️ Найдено {errors} критических проблем[/]")
        raise typer.Exit(1)
    elif warnings > 0:
        console.print(f"\n[yellow]⚡ Найдено {warnings} предупреждений[/]")
    else:
        console.print("\n[green]✅ Все проверки пройдены успешно![/]")


@app.command()
def tui():
    """Запустить интерактивный TUI интерфейс."""
    run_tui_ui()

def run_tui_ui():
    """Запустить TUI."""
    try:
        from rusadmin.tui.app import RusAdminTUI
        app = RusAdminTUI()
        app.run()
    except ImportError as e:
        console.print(f"[red]Ошибка загрузки TUI: {e}[/red]")
        console.print("[yellow]Используйте 'ra chat' для текстового режима[/yellow]")
        raise typer.Exit(1)


@app.command()
def agent_cmd(
    task: str = typer.Argument(
        None,
        help="Задача для агента (например: 'проверить систему и настроить nginx')"
    ),
    chat_mode: bool = typer.Option(
        False, "--chat", "-c",
        help="Интерактивный чат с агентом"
    ),
    max_iterations: int = typer.Option(
        10, "--max-iterations", "-i",
        help="Максимум итераций агента"
    ),
    verbose: bool = typer.Option(
        False, "--verbose", "-v",
        help="Показывать мысли и действия агента"
    ),
):
    """🤖 Qwen-агент: интеллектуальное выполнение задач с инструментами.

    Агент работает по циклу: Thought → Action → Observation → Answer

    Доступные инструменты:
    - execute_command: Выполнение shell команд
    - check_infrastructure: Проверка компонентов (cryptopro, yandex_cloud, etc)
    - get_platform_info: Информация о системе
    - write_file: Запись файлов (конфиги, скрипты)
    - read_file: Чтение файлов

    Примеры:

    [dim]# Одноразовая задача[/dim]
    ra agent "проверить систему и установить nginx"

    [dim]# Интерактивный чат[/dim]
    ra agent --chat

    [dim]# С подробным выводом[/dim]
    ra agent "настроить КриптоПро" -v
    """
    from rusadmin.agent import QwenAgent, create_default_tools
    from rusadmin.providers.factory import create_provider

    session = Session(config)
    llm_provider = create_provider(config)

    # Создаём инструменты
    tools = create_default_tools()

    console.print(Panel(
        "[bold cyan]🤖 Qwen-агент[/bold cyan]\n"
        f"Макс. итераций: {max_iterations}\n"
        f"Инструментов: {len(tools)}\n"
        f"Модель: {config.model}",
        title="Агент готов к работе",
        border_style="cyan"
    ))

    if chat_mode:
        # Интерактивный режим
        agent = QwenAgent(
            llm_provider=llm_provider,
            tools=tools,
            max_iterations=max_iterations,
            verbose=verbose,
            context=session.context,
        )
        agent.chat(task)
    elif task:
        # Одноразовая задача
        agent = QwenAgent(
            llm_provider=llm_provider,
            tools=tools,
            max_iterations=max_iterations,
            verbose=verbose,
            context=session.context,
        )

        with console.status("[dim]Агент думает...[/]", spinner="dots"):
            result = agent.run(task)

        if result.success:
            console.print(f"\n[green]✅ Задача выполнена за {result.steps_taken} шагов[/]")
        else:
            console.print(f"\n[red]❌ Не удалось выполнить: {result.error or 'превышены итерации'}[/]")

        # Сохраняем в историю
        session.add_interaction(task, result.to_dict())
    else:
        console.print("[yellow]Укажите задачу или используйте --chat для интерактивного режима[/]")
        console.print("[dim]Пример: ra agent 'проверить систему'[/]")


@app.command()
def run(
    task: str = typer.Argument(
        ..., 
        help="Задача для выполнения (например: 'настроить nginx с ГОСТ')"
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", "-n", 
        help="Режим симуляции (не выполнять команды)"
    ),
    auto: bool = typer.Option(
        False, "--auto", "-a",
        help="Автоматический режим (опасно - без подтверждения!)"
    ),
    edit: bool = typer.Option(
        True, "--edit/--no-edit", "-e/-E",
        help="Интерактивное редактирование плана перед выполнением"
    ),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o",
        help="Сохранить план в файл"
    ),
    from_file: Optional[Path] = typer.Option(
        None, "--from-file", "-f",
        help="Загрузить план из файла"
    ),
):
    """[bold green]🤖 Агентный режим:[/] планирование и выполнение задачи по шагам.
    
    Генерирует план выполнения задачи и выполняет его пошагово с подтверждением.
    Перед выполнением можно редактировать шаги (команды, добавлять, удалять).
    
    [bold]Примеры:[/]
    
    [dim]# Запуск с редактированием плана (по умолчанию)[/dim]
    
    ra run "настроить nginx с поддержкой ГОСТ"
    
    [dim]# Показать что будет сделано, без выполнения[/dim]
    
    ra run "обновить PostgreSQL" --dry-run
    
    [dim]# Без редактирования плана[/dim]
    
    ra run "включить сервис" --no-edit
    
    [dim]# Выполнить сохранённый план[/dim]

    ra run "восстановление" --from-file backup-plan.yaml
    """
    from rusadmin.agent import TaskPlanner, StepExecutor
    from rusadmin.agent.types import Plan
    
    session = Session(config)
    llm_provider = create_provider(config)
    
    # Проверяем режим
    if auto:
        console.print("[red bold]⚠️ ВНИМАНИЕ: Автоматический режим без подтверждения![/]")
        console.print("[red]Команды будут выполняться автоматически.[/]")
        if not Confirm.ask("Продолжить?", default=False):
            raise typer.Exit()
    
    if from_file and from_file.exists():
        # Загружаем существующий план
        import yaml
        plan_data = yaml.safe_load(from_file.read_text())
        plan = Plan(**plan_data)
        console.print(f"[green]📂 План загружен из {from_file}[/]")
    else:
        # Создаём новый план
        console.print(Panel(
            f"[bold]Задача:[/] {task}\n"
            f"[dim]Контекст: {config.defaults.os}, {config.defaults.crypto}[/]",
            title="🤖 Создание плана",
            border_style="blue"
        ))
        
        with console.status("[dim]Генерация плана...[/]", spinner="dots"):
            planner = TaskPlanner(llm_provider)
            plan = planner.create_plan(task, session.context)
        
        console.print(f"[green]✅ План создан: {len(plan.steps)} шагов[/]")
        
        # Показываем анализ
        if hasattr(plan, 'analysis') and plan.analysis:
            console.print(Panel(
                plan.analysis,
                title="📋 Анализ задачи",
                border_style="cyan"
            ))
        
        # Показываем риски
        if hasattr(plan, 'risks') and plan.risks:
            console.print("[yellow]⚠️ Потенциальные риски:[/]")
            for risk in plan.risks:
                console.print(f"  • {risk}")
    
    # Показываем план
    console.print("\n" + "=" * 50)
    console.print(plan.to_markdown())
    console.print("=" * 50 + "\n")
    
    # Сохраняем план если запрошено
    if output:
        import yaml
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(yaml.dump(plan.__dict__, allow_unicode=True))
        console.print(f"[green]💾 План сохранён в {output}[/]")
    
    # Подтверждение перед выполнением
    if not dry_run:
        console.print("\n")
        if not Confirm.ask("Начать выполнение плана?", default=True):
            console.print("[yellow]❌ Выполнение отменено[/]")
            raise typer.Exit(0)
    
    # Выполняем план
    executor = StepExecutor(
        auto_confirm=auto,
        dry_run=dry_run,
    )
    
    success, final_plan = executor.execute_plan(plan)
    
    # Итог
    if success:
        console.print("\n[green bold]🎉 Задача выполнена успешно![/]")
    else:
        console.print("\n[red bold]⚠️ Задача завершена с ошибками[/]")
    
    # Сохраняем результат если нужно
    if output and not from_file:
        import yaml
        result_file = output.parent / f"{output.stem}-result.yaml"
        result_file.write_text(yaml.dump(final_plan.__dict__, allow_unicode=True))
        console.print(f"[dim]Результат сохранён в {result_file}[/]")
    
    raise typer.Exit(0 if success else 1)


def main():
    """Точка входа."""
    app()


if __name__ == "__main__":
    main()
