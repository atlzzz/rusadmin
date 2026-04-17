"""Экран агентного режима — современный стиль."""

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import (
    Button,
    Footer,
    Header,
    Input,
    Label,
    Markdown,
    Static,
    TabbedContent,
    Tree,
)

from rusadmin.agent import QwenAgent, StepExecutor, TaskPlanner, create_default_tools
from rusadmin.agent.types import Plan, Step, StepResult, StepStatus
from rusadmin.core.session import Session
from rusadmin.providers.factory import create_provider


class AgentScreen(Screen):
    """Современный экран агентного режима."""

    BINDINGS = [
        Binding("escape", "app.pop_screen", "Назад", show=True),
        Binding("ctrl+enter", "run_task", "Выполнить", show=True),
        Binding("ctrl+r", "run_plan", "Запуск плана", show=True),
    ]

    def __init__(self, config, session, **kwargs):
        super().__init__(**kwargs)
        self.config = config
        self.session = session
        self.provider = None
        self.current_plan: Plan | None = None
        self._init_provider()

    def _init_provider(self) -> None:
        try:
            self.provider = create_provider(self.config)
        except Exception as e:
            self.notify(f"⚠ Ошибка провайдера: {e}", severity="warning")

    # ====== COMPOSE ======

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)

        with Vertical(id="agent-container"):
            # Панель ввода
            with Horizontal(id="agent-input-panel"):
                yield Input(
                    placeholder="Опишите задачу (например: 'проверить систему и настроить nginx')...",
                    id="agent-task-input",
                )
                with Horizontal(id="agent-buttons"):
                    yield Button("🧠 Создать план", id="btn-plan", variant="default")
                    yield Button("⚡ Qwen-агент", id="btn-qwen-agent", variant="primary")
                    yield Button("▶️ Запустить", id="btn-run", variant="success")

            # Табы
            with TabbedContent("📋 План", "🔧 Шаги", "📤 Вывод"):
                with VerticalScroll(id="plan-tab"):
                    yield Markdown(
                        "# План ещё не создан\n\n"
                        "Введите задачу и нажмите **Создать план** или **Qwen-агент**",
                        id="plan-display",
                    )

                with Vertical(id="steps-tab"):
                    tree = Tree("Шаги", id="steps-tree")
                    tree.root.expand()
                    yield tree

                with VerticalScroll(id="output-tab"):
                    yield Static("Вывод команд появится здесь...", id="agent-output")

            yield Static("Готов | Ctrl+Enter — выполнить задачу", id="agent-status")

        yield Footer()

    # ====== MOUNT ======

    def on_mount(self) -> None:
        self.query_one("#agent-task-input", Input).focus()

    # ====== INPUT ======

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "agent-task-input":
            self._run_qwen_agent()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        btn_id = event.button.id
        if btn_id == "btn-plan":
            self._create_plan()
        elif btn_id == "btn-qwen-agent":
            self._run_qwen_agent()
        elif btn_id == "btn-run":
            self._run_plan()

    # ====== QWEN AGENT ======

    def _run_qwen_agent(self) -> None:
        """Запустить Qwen-агент."""
        task = self.query_one("#agent-task-input", Input).value.strip()
        if not task:
            self.notify("Введите задачу", severity="warning")
            return

        if not self.provider:
            self.notify("Провайдер не инициализирован", severity="error")
            return

        self.query_one("#agent-status", Static).update("🔄 Агент думает...")
        self._append_output(f"\n{'='*60}\n🤖 Qwen-агент: {task}\n{'='*60}\n")

        def run():
            tools = create_default_tools()
            agent = QwenAgent(
                llm_provider=self.provider,
                tools=tools,
                max_iterations=15,
                verbose=False,
                context=self.session.context,
            )

            # Перехватываем вызовы инструментов
            original_execute = agent._execute_tool

            def hooked_execute(tool_name, tool_input):
                self.call_from_thread(
                    self._append_output,
                    f"🔧 {tool_name}({tool_input})\n"
                )
                result = original_execute(tool_name, tool_input)
                self.call_from_thread(
                    self._append_output,
                    f"📤 {result[:500]}...\n\n" if len(result) > 500 else f"📤 {result}\n\n"
                )
                return result

            agent._execute_tool = hooked_execute

            result = agent.run(task)

            if result.success:
                self.call_from_thread(
                    self._append_output,
                    f"\n✅ Задача выполнена за {result.steps_taken} шагов\n"
                )
                self.call_from_thread(
                    self._update_plan_display,
                    f"## ✅ Задача выполнена\n\n{result.answer}"
                )
                self.call_from_thread(
                    self.query_one("#agent-status", Static).update,
                    "✅ Выполнено"
                )
                self.call_from_thread(
                    self.notify, "✅ Агент завершил задачу", severity="success"
                )
            else:
                self.call_from_thread(
                    self._append_output,
                    f"\n❌ Ошибка: {result.error or 'превышены итерации'}\n"
                )
                self.call_from_thread(
                    self.query_one("#agent-status", Static).update,
                    "❌ Ошибка"
                )
                self.call_from_thread(
                    self.notify, f"⚠ {result.error}", severity="warning"
                )

        self.run_worker(run(), exclusive=True)

    # ====== PLAN ======

    def _create_plan(self) -> None:
        task = self.query_one("#agent-task-input", Input).value.strip()
        if not task:
            self.notify("Введите задачу", severity="warning")
            return

        if not self.provider:
            self.notify("Провайдер не инициализирован", severity="error")
            return

        self.query_one("#agent-status", Static).update("📝 Генерация плана...")

        def generate():
            planner = TaskPlanner(self.provider)
            plan = planner.create_plan(task, self.session.context)
            self.current_plan = plan
            self.call_from_thread(self._update_plan_display, plan.to_markdown())
            self.call_from_thread(self._update_steps_tree, plan)
            self.call_from_thread(
                self.query_one("#agent-status", Static).update,
                f"План создан: {len(plan.steps)} шагов"
            )
            self.call_from_thread(
                self.notify, f"📋 План: {len(plan.steps)} шагов", severity="information"
            )

        self.run_worker(generate(), exclusive=True)

    def _update_plan_display(self, markdown_text: str) -> None:
        self.query_one("#plan-display", Markdown).update(markdown_text)

    def _update_steps_tree(self, plan: Plan) -> None:
        tree = self.query_one("#steps-tree", Tree)
        tree.root.remove_children()
        for step in plan.steps:
            icon = self._step_icon(step.status)
            node = tree.root.add_leaf(f"{icon} Шаг {step.id}: {step.description}")
            if step.command:
                node.add_leaf(f"⚡ {step.command[:60]}")
            if step.rollback_command:
                node.add_leaf(f"🔄 {step.rollback_command[:60]}")

    def _step_icon(self, status: StepStatus) -> str:
        icons = {
            StepStatus.PENDING: "⬜",
            StepStatus.APPROVED: "📋",
            StepStatus.RUNNING: "⏳",
            StepStatus.COMPLETED: "✅",
            StepStatus.FAILED: "❌",
            StepStatus.SKIPPED: "⏭️",
        }
        return icons.get(status, "⬜")

    # ====== RUN PLAN ======

    def _run_plan(self) -> None:
        if not self.current_plan:
            self.notify("Сначала создайте план", severity="warning")
            return

        self.query_one("#agent-status", Static).update("▶️ Выполнение плана...")

        def execute():
            executor = StepExecutor(dry_run=False)

            def on_step_start(step: Step):
                self.call_from_thread(
                    self._append_output,
                    f"\n▶️ Шаг {step.id}: {step.description}\n"
                )
                if step.command:
                    self.call_from_thread(
                        self._append_output,
                        f"$ {step.command}\n"
                    )

            def on_step_complete(step: Step, result: StepResult):
                status = "✅" if result.is_success() else "❌"
                self.call_from_thread(
                    self._append_output,
                    f"{status} Шаг {step.id}: {result.summary()}\n"
                )
                if result.stdout:
                    self.call_from_thread(self._append_output, result.stdout)
                if result.stderr:
                    self.call_from_thread(self._append_output, f"[stderr] {result.stderr}\n")

            executor.on_step_start = on_step_start
            executor.on_step_complete = on_step_complete

            success, final_plan = executor.execute_plan(self.current_plan)
            self.current_plan = final_plan

            if success:
                self.call_from_thread(
                    self._append_output,
                    "\n✅ План выполнен!\n"
                )
                self.call_from_thread(
                    self.query_one("#agent-status", Static).update,
                    "✅ План выполнен"
                )
                self.call_from_thread(
                    self.notify, "✅ План выполнен!", severity="success"
                )
            else:
                self.call_from_thread(
                    self._append_output,
                    "\n⚠️ План выполнен с ошибками\n"
                )
                self.call_from_thread(
                    self.query_one("#agent-status", Static).update,
                    "⚠️ Ошибки"
                )
                self.call_from_thread(
                    self.notify, "⚠️ Есть ошибки", severity="warning"
                )

        self.run_worker(execute(), exclusive=True)

    # ====== HELPERS ======

    def _append_output(self, text: str) -> None:
        widget = self.query_one("#agent-output", Static)
        current = widget.renderable if hasattr(widget, 'renderable') else str(widget)
        widget.update(current + text)

    def action_run_task(self) -> None:
        self._run_qwen_agent()

    def action_run_plan(self) -> None:
        self._run_plan()
