"""Агентный модуль RusAdmin - Plan-and-Execute с подтверждением шагов и Qwen-агент.

Поддерживает два режима:
1. Plan-and-Execute: TaskPlanner + StepExecutor (классический)
2. QwenAgent: Thought → Action → Observation (новый)
"""

from rusadmin.agent.planner import TaskPlanner, get_platform_info
from rusadmin.agent.executor import StepExecutor
from rusadmin.agent.types import Plan, Step, StepResult
from rusadmin.agent.qwen_agent import QwenAgent, Tool, AgentResult
from rusadmin.agent.tool_factory import (
    create_default_tools,
    create_custom_tool,
    ALL_TOOLS,
)

__all__ = [
    # Классический режим
    "TaskPlanner",
    "StepExecutor",
    "Plan",
    "Step",
    "StepResult",
    "get_platform_info",
    # Qwen-агент
    "QwenAgent",
    "Tool",
    "AgentResult",
    # Фабрика инструментов
    "create_default_tools",
    "create_custom_tool",
    "ALL_TOOLS",
]
