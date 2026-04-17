"""Типы данных для агентного режима."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class StepStatus(Enum):
    """Статус выполнения шага."""
    PENDING = "pending"      # Ожидает выполнения
    APPROVED = "approved"    # Одобрен пользователем
    RUNNING = "running"      # Выполняется
    COMPLETED = "completed"  # Успешно выполнен
    FAILED = "failed"        # Ошибка
    SKIPPED = "skipped"      # Пропущен


class StepType(Enum):
    """Тип шага."""
    COMMAND = "command"      # Shell команда
    SCRIPT = "script"        # Python/bash скрипт
    CONFIG = "config"        # Изменение конфига
    CHECK = "check"          # Проверка состояния
    VERIFY = "verify"        # Верификация результата
    DECISION = "decision"    # Точка принятия решения


@dataclass
class Step:
    """Один шаг плана."""
    id: int
    description: str
    type: StepType
    command: Optional[str] = None
    script: Optional[str] = None
    expected_output: Optional[str] = None
    rollback_command: Optional[str] = None
    requires_confirmation: bool = True
    status: StepStatus = StepStatus.PENDING
    result: Optional["StepResult"] = None
    
    def to_markdown(self) -> str:
        """Отформатировать шаг для отображения."""
        lines = [
            f"### Шаг {self.id}: {self.description}",
            f"**Тип:** {self.type.value}",
        ]
        if self.command:
            lines.append(f"**Команда:** `{self.command}`")
        if self.expected_output:
            lines.append(f"**Ожидаемый результат:** {self.expected_output}")
        if self.rollback_command:
            lines.append(f"**Откат:** `{self.rollback_command}`")
        return "\n".join(lines)


@dataclass
class StepResult:
    """Результат выполнения шага."""
    success: bool
    stdout: str = ""
    stderr: str = ""
    exit_code: int = 0
    execution_time: float = 0.0
    error_message: Optional[str] = None
    
    def is_success(self) -> bool:
        """Проверить успешность."""
        return self.success and self.exit_code == 0
    
    def summary(self) -> str:
        """Краткое описание результата."""
        if self.is_success():
            return f"✅ Успешно ({self.execution_time:.1f}s)"
        return f"❌ Ошибка (код {self.exit_code}): {self.error_message or self.stderr[:100]}"


@dataclass
class Plan:
    """План выполнения задачи."""
    task: str
    context: Dict[str, Any] = field(default_factory=dict)
    steps: List[Step] = field(default_factory=list)
    current_step: int = 0
    created_at: Optional[str] = None
    
    def __post_init__(self):
        if self.created_at is None:
            from datetime import datetime
            self.created_at = datetime.now().isoformat()
    
    @property
    def is_complete(self) -> bool:
        """Все шаги выполнены?"""
        return all(
            s.status in (StepStatus.COMPLETED, StepStatus.SKIPPED)
            for s in self.steps
        )
    
    @property
    def has_failures(self) -> bool:
        """Есть ли неудачные шаги?"""
        return any(s.status == StepStatus.FAILED for s in self.steps)
    
    def get_current_step(self) -> Optional[Step]:
        """Получить текущий шаг."""
        if 0 <= self.current_step < len(self.steps):
            return self.steps[self.current_step]
        return None
    
    def next_step(self) -> Optional[Step]:
        """Перейти к следующему шагу."""
        self.current_step += 1
        return self.get_current_step()
    
    def to_markdown(self) -> str:
        """Отформатировать план как Markdown."""
        lines = [
            f"# 📋 План: {self.task}",
            "",
            f"**Контекст:** {self.context}",
            "",
            "## Шаги",
            "",
        ]
        
        for step in self.steps:
            status_icon = {
                StepStatus.PENDING: "⬜",
                StepStatus.APPROVED: "📋",
                StepStatus.RUNNING: "⏳",
                StepStatus.COMPLETED: "✅",
                StepStatus.FAILED: "❌",
                StepStatus.SKIPPED: "⏭️",
            }.get(step.status, "⬜")
            
            lines.append(f"{status_icon} **{step.id}.** {step.description}")
            if step.result:
                lines.append(f"   _{step.result.summary()}_")
        
        return "\n".join(lines)
    
    def get_summary(self) -> Dict[str, int]:
        """Сводка по плану."""
        return {
            "total": len(self.steps),
            "completed": sum(1 for s in self.steps if s.status == StepStatus.COMPLETED),
            "failed": sum(1 for s in self.steps if s.status == StepStatus.FAILED),
            "pending": sum(1 for s in self.steps if s.status == StepStatus.PENDING),
        }
