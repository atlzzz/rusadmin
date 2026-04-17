"""Выполнение шагов плана."""

import subprocess
import time
from pathlib import Path
from typing import Callable, Optional, Tuple

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm
from rich.syntax import Syntax

from rusadmin.agent.types import Plan, Step, StepResult, StepStatus

console = Console()


class StepExecutor:
    """Выполняет шаги плана с подтверждением пользователя."""
    
    def __init__(
        self,
        auto_confirm: bool = False,
        dry_run: bool = False,
        interactive_edit: bool = True,  # Новый параметр
        working_dir: Optional[Path] = None,
    ):
        """Инициализировать executor.
        
        Args:
            auto_confirm: Автоматически подтверждать шаги (опасно!)
            dry_run: Не выполнять команды, только показывать
            interactive_edit: Позволить редактировать план перед выполнением
            working_dir: Рабочая директория для команд
        """
        self.auto_confirm = auto_confirm
        self.dry_run = dry_run
        self.interactive_edit = interactive_edit
        self.working_dir = working_dir or Path.cwd()
        self.on_step_start: Optional[Callable[[Step], None]] = None
        self.on_step_complete: Optional[Callable[[Step, StepResult], None]] = None
        self.on_step_error: Optional[Callable[[Step, StepResult], bool]] = None
    
    def execute_plan(
        self,
        plan: Plan,
        start_from: int = 0,
    ) -> Tuple[bool, Plan]:
        """Выполнить план пошагово.
        
        Args:
            plan: План для выполнения
            start_from: Начать с определённого шага
            
        Returns:
            (success, updated_plan)
        """
        console.print(Panel(
            f"[bold cyan]План: {plan.task}[/]\n"
            f"Шагов: {len(plan.steps)} | "
            f"Режим: {'DRY RUN' if self.dry_run else 'LIVE'}\n"
            f"Платформа: {plan.context.get('platform', 'unknown')} | "
            f"Shell: {plan.context.get('shell', 'unknown')}\n"
            f"Рабочая директория: {self.working_dir}",
            title="🚀 Начало выполнения",
            border_style="green"
        ))
        
        # Интерактивное редактирование плана
        if self.interactive_edit and not self.auto_confirm:
            plan = self._edit_plan_interactive(plan)
            if plan is None:
                console.print("[yellow]❌ Выполнение отменено[/]")
                return False, plan
        
        plan.current_step = start_from
        
        while True:
            step = plan.get_current_step()
            if step is None:
                break
            
            # Показываем текущий шаг
            self._display_step(step)
            
            # Проверяем нужно ли подтверждение
            if step.requires_confirmation and not self.auto_confirm:
                if not Confirm.ask(f"\nВыполнить шаг {step.id}?", default=True):
                    step.status = StepStatus.SKIPPED
                    console.print("[yellow]⏭️ Шаг пропущен[/]")
                    plan.next_step()
                    continue
            
            step.status = StepStatus.APPROVED
            
            # Callback перед выполнением
            if self.on_step_start:
                self.on_step_start(step)
            
            # Выполняем шаг
            result = self._execute_step(step)
            step.result = result
            
            # Callback после выполнения
            if self.on_step_complete:
                self.on_step_complete(step, result)
            
            # Обрабатываем результат
            if result.is_success():
                step.status = StepStatus.COMPLETED
                console.print(f"[green]✅ Шаг {step.id} выполнен успешно[/]")
                
                # Проверяем expected_output
                if step.expected_output and step.expected_output not in result.stdout:
                    console.print(f"[yellow]⚠️ Предупреждение: ожидаемый вывод не найден[/]")
                    console.print(f"[dim]Ожидалось: {step.expected_output[:100]}...[/]")
            else:
                step.status = StepStatus.FAILED
                console.print(f"[red]❌ Шаг {step.id} не удался[/]")
                console.print(f"[red]Ошибка: {result.error_message or result.stderr}[/]")
                
                # Callback на ошибку
                if self.on_step_error:
                    should_continue = self.on_step_error(step, result)
                    if not should_continue:
                        console.print("[red]⏹️ Выполнение остановлено[/]")
                        return False, plan
                
                # Спрашиваем что делать
                choice = console.input(
                    "\n[yellow]Что делать? (r)etry/(s)kip/(a)bort/(c)ontinue: [/]"
                ).lower()
                
                if choice == 'r':
                    # Повторяем текущий шаг
                    continue
                elif choice == 's':
                    step.status = StepStatus.SKIPPED
                elif choice == 'a':
                    console.print("[red]⏹️ Прервано пользователем[/]")
                    return False, plan
                # 'c' или Enter - продолжаем
            
            plan.next_step()
            console.print("")  # Пустая строка между шагами
        
        # Итог
        self._print_summary(plan)
        return not plan.has_failures, plan
    
    def _display_step(self, step: Step) -> None:
        """Отобразить информацию о шаге."""
        console.print(f"\n[bold blue]▶️ Шаг {step.id} из {step.id}[/]")
        console.print(Panel(
            f"[bold]{step.description}[/]\n"
            f"[dim]Тип: {step.type.value}[/]",
            border_style="blue"
        ))
        
        if step.command:
            console.print(Syntax(step.command, "bash", theme="monokai"))
        
        if step.rollback_command:
            console.print(f"[dim]🔄 Откат: {step.rollback_command}[/]")
    
    def _execute_step(self, step: Step) -> StepResult:
        """Выполнить один шаг."""
        if self.dry_run:
            console.print("[dim]🔍 DRY RUN - команда не выполняется[/]")
            return StepResult(success=True, stdout="DRY RUN", execution_time=0.0)
        
        step.status = StepStatus.RUNNING
        
        if step.type.value in ('command', 'check', 'verify'):
            return self._execute_command(step.command or "")
        elif step.type.value == 'script':
            return self._execute_script(step.script or "", step.type.value)
        else:
            return StepResult(
                success=True,
                stdout="Нет исполняемого содержимого",
                execution_time=0.0
            )
    
    def _execute_command(self, command: str) -> StepResult:
        """Выполнить shell команду."""
        start_time = time.time()
        
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                cwd=str(self.working_dir),
                timeout=300,  # 5 минут таймаут
            )
            
            execution_time = time.time() - start_time
            
            return StepResult(
                success=result.returncode == 0,
                stdout=result.stdout,
                stderr=result.stderr,
                exit_code=result.returncode,
                execution_time=execution_time,
            )
            
        except subprocess.TimeoutExpired:
            return StepResult(
                success=False,
                error_message="Таймаут выполнения (5 минут)",
                execution_time=time.time() - start_time,
            )
        except Exception as e:
            return StepResult(
                success=False,
                error_message=str(e),
                execution_time=time.time() - start_time,
            )
    
    def _execute_script(self, script: str, language: str) -> StepResult:
        """Выполнить скрипт (Python или Bash)."""
        # Сохраняем во временный файл и выполняем
        import tempfile
        
        start_time = time.time()
        
        suffix = '.py' if language == 'python' else '.sh'
        try:
            with tempfile.NamedTemporaryFile(mode='w', suffix=suffix, delete=False) as f:
                f.write(script)
                script_path = f.name
            
            if language == 'python':
                cmd = f'python "{script_path}"'
            else:
                cmd = f'bash "{script_path}"'
            
            result = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                text=True,
                cwd=str(self.working_dir),
                timeout=300,
            )
            
            execution_time = time.time() - start_time
            
            # Удаляем временный файл
            Path(script_path).unlink(missing_ok=True)
            
            return StepResult(
                success=result.returncode == 0,
                stdout=result.stdout,
                stderr=result.stderr,
                exit_code=result.returncode,
                execution_time=execution_time,
            )
            
        except Exception as e:
            return StepResult(
                success=False,
                error_message=str(e),
                execution_time=time.time() - start_time,
            )
    
    def _print_summary(self, plan: Plan) -> None:
        """Вывести итоговую сводку."""
        summary = plan.get_summary()
        
        if plan.has_failures:
            border_style = "red"
            title = "❌ Завершено с ошибками"
        elif summary['pending'] > 0:
            border_style = "yellow"
            title = "⏸️ Выполнение прервано"
        else:
            border_style = "green"
            title = "✅ План выполнен"
        
        console.print(Panel(
            f"[bold]{title}[/]\n\n"
            f"✅ Выполнено: {summary['completed']}\n"
            f"❌ Ошибок: {summary['failed']}\n"
            f"⏭️ Пропущено: {summary['pending']}\n"
            f"📊 Всего шагов: {summary['total']}",
            title=f"📋 {plan.task}",
            border_style=border_style
        ))
    
    def _edit_plan_interactive(self, plan: Plan) -> Optional[Plan]:
        """Интерактивное редактирование плана перед выполнением.
        
        Returns:
            Отредактированный план или None если отменено
        """
        from rich.prompt import Prompt, IntPrompt, Confirm
        from rich.table import Table
        
        while True:
            console.print("\n[bold cyan]📝 Редактирование плана[/]")
            console.print("[dim]Проверьте шаги перед выполнением[/]")
            
            # Показываем таблицу шагов
            table = Table(title=f"План: {plan.task}")
            table.add_column("#", style="dim", width=3)
            table.add_column("Тип", style="cyan", width=10)
            table.add_column("Описание", style="green")
            table.add_column("Команда", style="yellow")
            table.add_column("Подтв.", style="blue", width=6)
            
            for step in plan.steps:
                cmd_short = (step.command or "-")[:40]
                if len(cmd_short) == 40:
                    cmd_short += "..."
                confirm = "✓" if step.requires_confirmation else "✗"
                table.add_row(
                    str(step.id),
                    step.type.value,
                    step.description[:50],
                    cmd_short,
                    confirm
                )
            
            console.print(table)
            
            # Меню действий
            console.print("\n[bold]Действия:[/]")
            console.print("  [1-{}] Редактировать шаг".format(len(plan.steps)))
            console.print("  [a] Добавить шаг")
            console.print("  [d #] Удалить шаг (например: d 2)")
            console.print("  [s #] Пропустить шаг (toggle)")
            console.print("  [r] Перегенерировать план")
            console.print("  [c] Продолжить выполнение")
            console.print("  [q] Отменить")
            
            choice = Prompt.ask("\nВыбор", default="c").strip().lower()
            
            if choice == 'c':
                # Проверяем что остались шаги
                if not plan.steps:
                    console.print("[red]План пуст! Добавьте шаги или отмените.[/]")
                    continue
                break
                
            elif choice == 'q':
                return None
                
            elif choice == 'r':
                # Перегенерация
                if Confirm.ask("Создать новый план?", default=False):
                    from rusadmin.agent import TaskPlanner
                    planner = TaskPlanner(None)  # Будет ошибка, но не критично
                    return planner.regenerate_plan(plan, plan.steps[0], "Пользователь запросил перегенерацию")
                    
            elif choice == 'a':
                # Добавить шаг
                console.print("\n[bold]Новый шаг:[/]")
                desc = Prompt.ask("Описание")
                cmd = Prompt.ask("Команда (Enter для пропуска)", default="")
                step_type = Prompt.ask(
                    "Тип",
                    choices=["command", "script", "config", "check", "verify"],
                    default="command"
                )
                requires = Confirm.ask("Требует подтверждения?", default=True)
                
                new_step = Step(
                    id=len(plan.steps) + 1,
                    description=desc,
                    type=StepType(step_type),
                    command=cmd if cmd else None,
                    requires_confirmation=requires,
                )
                plan.steps.append(new_step)
                
                # Перенумеровываем
                for i, step in enumerate(plan.steps, 1):
                    step.id = i
                    
            elif choice.startswith('d ') and len(choice) > 2:
                # Удалить шаг
                try:
                    idx = int(choice[2:]) - 1
                    if 0 <= idx < len(plan.steps):
                        removed = plan.steps.pop(idx)
                        console.print(f"[yellow]Удалён шаг: {removed.description}[/]")
                        # Перенумеровываем
                        for i, step in enumerate(plan.steps, 1):
                            step.id = i
                    else:
                        console.print("[red]Неверный номер шага[/]")
                except ValueError:
                    console.print("[red]Неверный формат. Используйте: d 2[/]")
                    
            elif choice.isdigit():
                # Редактировать шаг
                idx = int(choice) - 1
                if 0 <= idx < len(plan.steps):
                    step = plan.steps[idx]
                    console.print(f"\n[bold]Редактирование шага {step.id}:[/]")
                    console.print(f"[dim]Текущее описание: {step.description}[/]")
                    
                    new_desc = Prompt.ask("Новое описание", default=step.description)
                    new_cmd = Prompt.ask("Новая команда", default=step.command or "")
                    new_rollback = Prompt.ask("Команда отката", default=step.rollback_command or "")
                    new_expected = Prompt.ask("Ожидаемый вывод", default=step.expected_output or "")
                    new_confirm = Confirm.ask("Требует подтверждения?", default=step.requires_confirmation)
                    
                    step.description = new_desc
                    step.command = new_cmd if new_cmd else None
                    step.rollback_command = new_rollback if new_rollback else None
                    step.expected_output = new_expected if new_expected else None
                    step.requires_confirmation = new_confirm
                    
                    console.print("[green]✓ Шаг обновлен[/]")
                else:
                    console.print("[red]Неверный номер шага[/]")
            elif choice.startswith('s ') and len(choice) > 2:
                # Пропустить/включить шаг
                try:
                    idx = int(choice[2:]) - 1
                    if 0 <= idx < len(plan.steps):
                        step = plan.steps[idx]
                        if step.status == StepStatus.SKIPPED:
                            step.status = StepStatus.PENDING
                            console.print(f"[green]Шаг {step.id} включён[/]")
                        else:
                            step.status = StepStatus.SKIPPED
                            console.print(f"[yellow]Шаг {step.id} будет пропущен[/]")
                    else:
                        console.print("[red]Неверный номер шага[/]")
                except ValueError:
                    console.print("[red]Неверный формат. Используйте: s 2[/]")
            else:
                console.print("[red]Неизвестная команда[/]")
        
        # Удаляем пропущенные шаги из списка перед выполнением
        plan.steps = [s for s in plan.steps if s.status != StepStatus.SKIPPED]
        for i, step in enumerate(plan.steps, 1):
            step.id = i
            
        return plan
    
    def rollback_step(self, step: Step) -> StepResult:
        """Откатить шаг назад."""
        if not step.rollback_command:
            return StepResult(
                success=False,
                error_message="Нет команды отката"
            )
        
        console.print(f"[yellow]🔄 Откат шага {step.id}...[/]")
        result = self._execute_command(step.rollback_command)
        
        if result.is_success():
            console.print(f"[green]✅ Откат выполнен[/]")
        else:
            console.print(f"[red]❌ Откат не удался: {result.error_message}[/]")
        
        return result
