"""Управление сессиями и контекстом."""

from dataclasses import dataclass, field
from typing import Any, Dict, List

from rusadmin.core.config import RusAdminConfig


@dataclass
class Interaction:
    """Одно взаимодействие с агентом."""
    query: str
    result: Dict[str, Any]
    context: Dict[str, Any] = field(default_factory=dict)


class Session:
    """Сессия работы с RusAdmin."""
    
    def __init__(self, config: RusAdminConfig):
        self.config = config
        self.interactions: List[Interaction] = []
        self.context: Dict[str, Any] = {
            "os": config.defaults.os,
            "db": config.defaults.db,
            "cloud": config.defaults.cloud,
            "crypto": config.defaults.crypto,
            "web": config.defaults.web,
        }
    
    def add_interaction(self, query: str, result: Dict[str, Any]) -> None:
        """Добавить взаимодействие в историю сессии."""
        interaction = Interaction(query=query, result=result, context=self.context.copy())
        self.interactions.append(interaction)
        
        # Ограничиваем историю
        if len(self.interactions) > 20:
            self.interactions = self.interactions[-20:]
    
    def get_history_prompt(self, limit: int = 5) -> str:
        """Получить историю для включения в промпт."""
        if not self.interactions:
            return ""
        
        lines = ["Предыдущие запросы пользователя:"]
        for interaction in self.interactions[-limit:]:
            lines.append(f"Q: {interaction.query}")
            if interaction.result.get("command"):
                lines.append(f"A: {interaction.result['command']}")
        
        return "\n".join(lines)
    
    def update_context(self, key: str, value: Any) -> None:
        """Обновить контекст сессии."""
        self.context[key] = value
