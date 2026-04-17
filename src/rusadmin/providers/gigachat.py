"""GigaChat провайдер (Sber)."""

import json
from typing import Any, Dict, Optional

import httpx

from rusadmin.providers import LLMProvider


class GigaChatProvider(LLMProvider):
    """Провайдер GigaChat от Сбера."""
    
    DEFAULT_URL = "https://gigachat.devices.sberbank.ru/api/v1"
    
    def __init__(self, api_key: Optional[str], model: str = "GigaChat-Pro", base_url: Optional[str] = None):
        super().__init__(api_key, model, base_url or self.DEFAULT_URL)
        self.access_token: Optional[str] = None
    
    def _get_token(self) -> str:
        """Получить токен доступа."""
        if self.access_token:
            return self.access_token
        
        import base64
        import uuid
        import time
        
        # GigaChat требует OAuth
        rq_uid = str(uuid.uuid4())
        
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "RqUID": rq_uid,
            "Authorization": f"Basic {self.api_key}",
        }
        
        data = {"scope": "GIGACHAT_API_PERS"}
        
        response = httpx.post(
            f"{self.base_url}/oauth",
            headers=headers,
            data=data,
            timeout=30.0,
            verify=False  # GigaChat требует отключения проверки для dev-среды
        )
        response.raise_for_status()
        
        result = response.json()
        self.access_token = result["access_token"]
        return self.access_token
    
    def generate(self, query: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Отправить запрос к GigaChat."""
        token = self._get_token()
        
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {token}",
        }
        
        system_prompt = self._build_system_prompt(context)
        
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": query}
            ],
            "temperature": 0.3,
            "max_tokens": 2048,
        }
        
        response = httpx.post(
            f"{self.base_url}/chat/completions",
            headers=headers,
            json=payload,
            timeout=60.0,
            verify=False
        )
        response.raise_for_status()
        
        result = response.json()
        content = result["choices"][0]["message"]["content"]
        
        return self._parse_response(content)
    
    def _parse_response(self, content: str) -> Dict[str, Any]:
        """Парсить ответ GigaChat."""
        result = {
            "raw": content,
            "explanation": content,
            "command": None,
            "code": None,
            "language": None,
            "warnings": []
        }
        
        # Пытаемся найти команду в кодовых блоках
        import re
        
        # Bash команды
        bash_match = re.search(r'```bash\s*\n(.*?)\n```', content, re.DOTALL)
        if bash_match:
            result["command"] = bash_match.group(1).strip()
            result["result_type"] = "bash"
        
        # Если нет bash, ищем шелл
        if not result["command"]:
            shell_match = re.search(r'```(?:sh|shell)?\s*\n(.*?)\n```', content, re.DOTALL)
            if shell_match:
                result["command"] = shell_match.group(1).strip()
                result["result_type"] = "shell"
        
        # Python код
        py_match = re.search(r'```python\s*\n(.*?)\n```', content, re.DOTALL)
        if py_match:
            result["code"] = py_match.group(1).strip()
            result["language"] = "python"
            if not result["result_type"]:
                result["result_type"] = "python"
        
        return result
