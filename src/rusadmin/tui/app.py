"""RusAdmin TUI — Современный чат-интерфейс с Qwen-агентом."""

import datetime
from pathlib import Path
from typing import Optional

import pyperclip
from rich.markdown import Markdown
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.reactive import reactive
from textual.widgets import (
    Button,
    Footer,
    Header,
    Input,
    Label,
    Markdown,
    Static,
    Tabs,
    Tree,
)

from rusadmin.core import get_config
from rusadmin.core.session import Session
from rusadmin.providers.factory import create_provider
from rusadmin.tui.agent_screen import AgentScreen


class ChatMessage(Vertical):
    """Виджет одного сообщения в чате."""

    def __init__(
        self,
        text: str,
        is_user: bool = False,
        msg_type: str = "text",
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.text = text
        self.is_user = is_user
        self.msg_type = msg_type  # "text", "thought", "tool", "code"

    def compose(self) -> ComposeResult:
        if self.is_user:
            yield Static("👤 Вы", classes="msg-header")
            yield Markdown(self.text, classes="user-msg")
        else:
            if self.msg_type == "thought":
                yield Static("💭 Мысль агента", classes="thought-label")
                yield Markdown(self.text, classes="agent-thought")
            elif self.msg_type == "tool":
                yield Static("🔧 Инструмент", classes="tool-name")
                yield Markdown(self.text, classes="agent-tool")
            else:
                yield Static("🤖 RusAdmin", classes="msg-header")
                yield Markdown(self.text, classes="agent-msg")


class ThinkingIndicator(Static):
    """Индикатор 'думаю...'."""

    def __init__(self, **kwargs):
        super().__init__("⏳ Думаю...", id="thinking-spinner", **kwargs)


class RusAdminTUI(App):
    """Современный TUI для RusAdmin с поддержкой чата и Qwen-агента."""

    CSS_PATH = "app.tcss"
    TITLE = "RusAdmin 🇷🇺 — CLI-агент для сисадминов"
    SUB_TITLE = "Чат"

    BINDINGS = [
        Binding("ctrl+q", "quit", "Выход", show=True),
        Binding("ctrl+n", "new_chat", "Новый чат", show=True),
        Binding("ctrl+enter", "submit", "Отправить", show=True),
        Binding("ctrl+c", "copy_last", "Копировать", show=True),
        Binding("ctrl+p", "agent_mode", "Агент", show=True),
        Binding("ctrl+d", "toggle_dark", "Тема", show=False),
        Binding("f1", "help", "Помощь", show=True),
    ]

    last_response_text = reactive("")

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.config = get_config()
        self.session = Session(self.config)
        self.provider = None
        self.chat_messages: list[tuple[str, bool, str]] = []  # (text, is_user, type)
        self.current_response_md = ""

    # ====== COMPOSE ======

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True, id="app-header")

        yield Tabs("💬 Чат", "🤖 Агент", id="main-tabs")

        with Vertical(id="content"):
            # Левая панель — история
            with Vertical(id="sidebar"):
                yield Static("📜 История", id="sidebar-header")
                tree = Tree("Сеансы", id="history-tree")
                tree.root.expand()
                yield tree

                with Vertical(id="sidebar-footer"):
                    yield Static("💡 Enter — отправить", id="hint-text")

            # Правая панель — чат (по умолчанию)
            with Vertical(id="chat-pane"):
                # Область сообщений
                self.chat_container = VerticalScroll(id="chat-messages")
                yield self.chat_container

                # Welcome экран
                yield self._build_welcome()

                # Поле ввода
                with Horizontal(id="input-bar"):
                    yield Input(
                        placeholder="Введите запрос... (Ctrl+Enter для отправки)",
                        id="chat-input",
                    )
                    yield Button("➤ Отправить", id="send-btn", variant="success")

        yield Static(self._status_text(), id="status-bar")
        yield Footer()

    def _build_welcome(self) -> Static:
        """Построить приветственное сообщение."""
        welcome = Static(
            "# 🇷🇺 Добро пожаловать в RusAdmin!\n\n"
            "Интеллектуальный CLI-агент для системных администраторов.\n\n"
            "## Возможности\n\n"
            "- **💬 Чат** — задавайте вопросы на русском языке\n"
            "- **🤖 Агент** — автономное выполнение задач с инструментами\n"
            "- **🔧 Инструменты** — проверка системы, выполнение команд, работа с файлами\n\n"
            "## Российская специфика\n\n"
            "- Astra Linux, РОСА, ALT Linux\n"
            "- КриптоПро, ViPNet, JaCarta\n"
            "- Yandex Cloud, VK Cloud, Selectel\n"
            "- PostgresPro, ClickHouse\n\n"
            "## Примеры запросов\n\n"
            "```\n"
            "настроить nginx на Astra Linux с ГОСТ\n"
            "проверить сертификаты КриптоПро\n"
            "создать systemd сервис для приложения\n"
            "настроить PostgreSQL для максимальной безопасности\n"
            "```\n\n"
            "**Нажмите `Ctrl+P` для агентного режима** или просто введите запрос.",
            id="welcome",
        )
        return welcome

    # ====== MOUNT ======

    def on_mount(self) -> None:
        self.query_one("#chat-input", Input).focus()
        self._init_provider()

    def _init_provider(self) -> None:
        """Инициализация LLM провайдера."""
        try:
            self.provider = create_provider(self.config)
            self.notify("✓ Провайдер инициализирован", severity="information", timeout=2)
        except Exception as e:
            self.notify(f"⚠ Ошибка провайдера: {e}", severity="warning", timeout=5)

    # ====== TABS ======

    def on_tabs_tab_activated(self, event: Tabs.TabActivated) -> None:
        """Переключение вкладок."""
        tab_label = event.tab.label
        if "Агент" in str(tab_label):
            self.action_agent_mode()
            # Возвращаем на чат
            self.query_one("#main-tabs", Tabs).active = "💬 Чат"

    # ====== INPUT ======

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "chat-input":
            self._send_query()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "send-btn":
            self._send_query()

    def action_submit(self) -> None:
        self._send_query()

    # ====== SEND QUERY ======

    def _send_query(self) -> None:
        """Отправить запрос."""
        try:
            input_widget = self.query_one("#chat-input", Input)
        except Exception:
            self.notify("✗ Чат не доступен", severity="error")
            return

        query = input_widget.value.strip()
        if not query:
            return

        if not self.provider:
            self.notify("✗ Провайдер не инициализирован", severity="error")
            return

        # Скрываем welcome
        try:
            welcome = self.query_one("#welcome")
            welcome.remove()
        except Exception:
            pass

        # Добавляем сообщение пользователя
        self._add_message(query, is_user=True)
        input_widget.value = ""

        # Показываем индикатор
        self._show_thinking(True)

        # Запускаем генерацию
        self.run_worker(self._generate_response(query), exclusive=True)

    async def _generate_response(self, query: str) -> None:
        """Генерация ответа в фоне."""
        try:
            result = self.provider.generate(query, self.session.context)
            self.session.add_interaction(query, result)

            # Форматируем
            formatted = self._format_result(result)
            self.current_response_md = formatted

            self.call_from_thread(self._show_thinking, False)
            self.call_from_thread(self._add_message, formatted, False, "text")
            self.call_from_thread(self._add_history_node, query)
            self.call_from_thread(self.notify, "✓ Ответ получен", severity="success", timeout=2)

        except Exception as e:
            self.call_from_thread(self._show_thinking, False)
            self.call_from_thread(self._add_message, f"⚠️ **Ошибка:** {e}", False, "text")
            self.call_from_thread(self.notify, f"✗ {e}", severity="error", timeout=5)
        finally:
            self.call_from_thread(self._update_status)

    # ====== CHAT ======

    def _add_message(self, text: str, is_user: bool = False, msg_type: str = "text") -> None:
        """Добавить сообщение в чат."""
        msg = ChatMessage(text, is_user=is_user, msg_type=msg_type)
        self.chat_container.mount(msg)
        self.chat_container.scroll_end()
        self.chat_messages.append((text, is_user, msg_type))

    def _add_thought(self, text: str) -> None:
        """Добавить мысль агента."""
        msg = ChatMessage(text, is_user=False, msg_type="thought")
        self.chat_container.mount(msg)
        self.chat_container.scroll_end()

    def _add_tool_call(self, tool_name: str, input_data: dict) -> None:
        """Добавить выз инструмента."""
        text = f"**{tool_name}**\n```json\n{input_data}\n```"
        msg = ChatMessage(text, is_user=False, msg_type="tool")
        self.chat_container.mount(msg)
        self.chat_container.scroll_end()

    def _show_thinking(self, show: bool) -> None:
        """Показать/скрыть индикатор мышления."""
        try:
            existing = self.query_one("#thinking-spinner")
        except Exception:
            existing = None

        if show and not existing:
            spinner = ThinkingIndicator()
            self.chat_container.mount(spinner)
            self.chat_container.scroll_end()
        elif not show and existing:
            existing.remove()

    # ====== FORMAT ======

    def _format_result(self, result: dict) -> str:
        """Форматировать результат LLM."""
        parts = []

        if result.get("explanation"):
            parts.append(result["explanation"])

        if result.get("command"):
            parts.append(f"```bash\n{result['command']}\n```")

        if result.get("code"):
            lang = result.get("language", "text")
            parts.append(f"```{lang}\n{result['code']}\n```")

        if result.get("warnings"):
            warn = "\n".join(f"⚠️ {w}" for w in result["warnings"])
            parts.append(warn)

        if not parts:
            parts.append(result.get("raw", "Нет ответа"))

        return "\n\n".join(parts)

    # ====== HISTORY ======

    def _add_history_node(self, query: str) -> None:
        """Добавить узел в дерево истории."""
        tree = self.query_one("#history-tree", Tree)
        now = datetime.datetime.now().strftime("%H:%M")
        short = query[:35] + "..." if len(query) > 35 else query
        tree.root.add_leaf(f"{now} {short}")

    # ====== ACTIONS ======

    def action_new_chat(self) -> None:
        """Новый чат."""
        # Очищаем сообщения
        for child in list(self.chat_container.children):
            child.remove()
        self.chat_messages.clear()
        self.current_response_md = ""

        # Восстанавливаем welcome
        try:
            self.query_one("#welcome")
        except Exception:
            self.chat_container.mount(self._build_welcome())

        self.session = Session(self.config)
        try:
            tree = self.query_one("#history-tree", Tree)
            tree.root.remove_children()
        except Exception:
            pass
        self.notify("🔄 Чат очищен", severity="information", timeout=2)

    def action_copy_last(self) -> None:
        """Копировать последний ответ."""
        if self.current_response_md:
            try:
                pyperclip.copy(self.current_response_md)
                self.notify("📋 Скопировано в буфер", severity="information", timeout=2)
            except Exception:
                self.notify("⚠ Не удалось скопировать", severity="warning")

    def action_agent_mode(self) -> None:
        """Открыть экран агента."""
        self.push_screen(AgentScreen(self.config, self.session))

    def action_help(self) -> None:
        """Показать помощь."""
        help_md = (
            "## Горячие клавиши\n\n"
            "| Клавиша | Действие |\n"
            "|---------|----------|\n"
            "| `Ctrl+Enter` | Отправить |\n"
            "| `Ctrl+N` | Новый чат |\n"
            "| `Ctrl+Q` | Выход |\n"
            "| `Ctrl+C` | Копировать ответ |\n"
            "| `Ctrl+P` | Агентный режим |\n"
            "| `F1` | Помощь |\n"
        )
        self._add_message(help_md, is_user=False, msg_type="text")

    def _add_message(self, text: str, is_user: bool = False, msg_type: str = "text") -> None:
        """Добавить сообщение в чат."""
        msg = ChatMessage(text, is_user=is_user, msg_type=msg_type)
        self.chat_container.mount(msg)
        self.chat_container.scroll_end()
        self.chat_messages.append((text, is_user, msg_type))

    def action_toggle_dark(self) -> None:
        """Переключить тему."""
        self.dark = not self.dark
        theme = "тёмная" if self.dark else "светлая"
        self.notify(f"🎨 Тема: {theme}", severity="information", timeout=2)

    # ====== STATUS ======

    def _status_text(self) -> str:
        return (
            f"  🇷🇺 RusAdmin  |  "
            f"Провайдер: {self.config.provider}  |  "
            f"Модель: {self.config.model}  |  "
            f"ОС: {self.config.defaults.os}  |  "
            f"Крипто: {self.config.defaults.crypto}"
        )

    def _update_status(self) -> None:
        self.query_one("#status-bar", Static).update(self._status_text())


def run_tui():
    """Запустить TUI (alias для обратной совместимости)."""
    main()


def main():
    """Запустить TUI."""
    app = RusAdminTUI()
    app.run()


if __name__ == "__main__":
    main()
