"""Провайдеры LLM для RusAdmin."""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional


class LLMProvider(ABC):
    """Базовый класс для LLM провайдеров."""
    
    def __init__(self, api_key: Optional[str], model: str, base_url: Optional[str] = None):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
    
    @abstractmethod
    def generate(self, query: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Сгенерировать ответ на запрос."""
        pass
    
    def _build_system_prompt(self, context: Dict[str, Any]) -> str:
        """Собрать системный промпт."""
        from rusadmin.prompts.system import RUSSIAN_SYSADMIN_PROMPT
        
        context_info = f"""
Текущий контекст:
- ОС: {context.get('os', 'не указана')}
- СУБД: {context.get('db', 'не указана')}
- Облако: {context.get('cloud', 'не указано')}
- Криптография: {context.get('crypto', 'не указана')}
- Веб-сервер: {context.get('web', 'не указан')}
"""
        return RUSSIAN_SYSADMIN_PROMPT + context_info
