"""Ollama провайдер для локальных моделей."""

from typing import Any, Dict, Optional

import httpx

from rusadmin.providers import LLMProvider


class OllamaProvider(LLMProvider):
    """Провайдер для локальных моделей через Ollama."""
    
    DEFAULT_URL = "http://localhost:11434"
    
    def __init__(self, api_key: Optional[str] = None, model: str = "llama2", base_url: Optional[str] = None):
        super().__init__(api_key, model, base_url or self.DEFAULT_URL)
    
    def generate(self, query: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Отправить запрос к Ollama."""
        system_prompt = self._build_system_prompt(context)
        
        payload = {
            "model": self.model,
            "prompt": f"{system_prompt}\n\nПользователь: {query}\n\nАссистент:",
            "stream": False,
            "options": {
                "temperature": 0.3,
            }
        }
        
        response = httpx.post(
            f"{self.base_url}/api/generate",
            json=payload,
            timeout=120.0
        )
        response.raise_for_status()
        
        result = response.json()
        content = result["response"]
        
        return self._parse_response(content)
    
    def _parse_response(self, content: str) -> Dict[str, Any]:
        """Парсить ответ Ollama."""
        result = {
            "raw": content,
            "explanation": content,
            "command": None,
            "code": None,
            "language": None,
            "warnings": []
        }
        
        import re
        
        # Ищем код в блоках
        bash_match = re.search(r'```(?:bash|sh|shell)\s*\n(.*?)\n```', content, re.DOTALL)
        if bash_match:
            result["command"] = bash_match.group(1).strip()
            result["result_type"] = "bash"
        
        py_match = re.search(r'```python\s*\n(.*?)\n```', content, re.DOTALL)
        if py_match:
            result["code"] = py_match.group(1).strip()
            result["language"] = "python"
            if not result.get("result_type"):
                result["result_type"] = "python"
        
        return result
