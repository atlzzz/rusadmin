"""OpenRouter провайдер для доступа к открытым моделям.

Поддерживаемые бесплатные модели для системного администрирования:
- google/gemma-2-9b-it:free - легкая и быстрая
- microsoft/phi-3-mini-4k-instruct:free - хорошо следует инструкциям  
- mistralai/mistral-7b-instruct:free - популярная open-source
- nousresearch/hermes-3-llama-3.1-405b:free - мощная модель

Документация: https://openrouter.ai/docs
"""

import json
import re
from typing import Any, Dict, Optional

import httpx

from rusadmin.providers import LLMProvider


class OpenRouterProvider(LLMProvider):
    """Провайдер для OpenRouter API.
    
    OpenRouter предоставляет доступ к множеству открытых моделей
    через единый API, совместимый с OpenAI.
    """
    
    BASE_URL = "https://openrouter.ai/api/v1"
    
    # Рекомендуемые бесплатные модели
    FREE_MODELS = {
        "google/gemma-2-9b-it:free": "Gemma 2 9B (Google) - лёгкая, быстрая",
        "microsoft/phi-3-mini-4k-instruct:free": "Phi-3 Mini (Microsoft) - инструктивная",
        "mistralai/mistral-7b-instruct:free": "Mistral 7B Instruct - сбалансированная",
        "nousresearch/hermes-3-llama-3.1-405b:free": "Hermes 3 405B - мощная, медленная",
        "meta-llama/llama-3.2-3b-instruct:free": "Llama 3.2 3B (Meta) - компактная",
        "qwen/qwen-2.5-coder-32b-instruct:free": "Qwen 2.5 Coder 32B - для кода",
    }
    
    # Платные модели (для справки)
    RECOMMENDED_MODELS = {
        "anthropic/claude-3.5-sonnet": "Claude 3.5 Sonnet - лучшая для системного администрирования",
        "anthropic/claude-3.5-haiku": "Claude 3.5 Haiku - быстрая и качественная",
        "openai/gpt-4o-mini": "GPT-4o Mini - быстрая, недорогая",
    }
    
    def __init__(
        self, 
        api_key: str, 
        model: str = "qwen/qwen-2.5-coder-32b-instruct:free",
        base_url: Optional[str] = None
    ):
        """Инициализировать OpenRouter провайдер.
        
        Args:
            api_key: API ключ от OpenRouter (получить на https://openrouter.ai/keys)
            model: Название модели, например "google/gemma-2-9b-it:free"
            base_url: Опционально, обычно не нужно менять
        """
        super().__init__(api_key, model, base_url or self.BASE_URL)
        
        if not api_key:
            raise ValueError(
                "OpenRouter требует API ключ. "
                "Получите его на https://openrouter.ai/keys"
            )
    
    def generate_with_history(
        self,
        messages: list[Dict[str, str]],
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Отправить запрос с полной историей сообщений (для агентного режима).

        Args:
            messages: Список сообщений в формате [{"role": "...", "content": "..."}]
            context: Опциональный контекст (не используется в этом методе)

        Returns:
            Распарсенный ответ
        """
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.3,
            "max_tokens": 4096,
            "top_p": 0.9,
        }

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
            "HTTP-Referer": "https://rusadmin.local",
            "X-Title": "RusAdmin CLI - Agent Mode",
        }

        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
                timeout=180.0  # Увеличенный таймаут для агентного режима
            )

            # Обработка ошибок
            if response.status_code == 401:
                raise RuntimeError(
                    "Неверный API ключ. "
                    "Проверьте ключ на https://openrouter.ai/keys"
                )
            elif response.status_code == 402:
                raise RuntimeError(
                    "Требуется оплата или закончились бесплатные токены. "
                    "Попробуйте другую :free модель или добавьте кредиты."
                )
            elif response.status_code == 429:
                raise RuntimeError(
                    "Превышен лимит запросов. "
                    "Подождите немного или используйте другую модель."
                )

            response.raise_for_status()
            result = response.json()

        except httpx.TimeoutException:
            raise RuntimeError(
                f"Таймаут при запросе к {self.model}. "
                "Попробуйте более быструю модель или повторите позже."
            )
        except httpx.HTTPStatusError as e:
            error_msg = self._parse_error(e)
            raise RuntimeError(f"OpenRouter API error: {error_msg}") from e

        return self._extract_response(result)

    def generate(self, query: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Отправить запрос к OpenRouter API.

        Args:
            query: Запрос пользователя
            context: Контекст (OS, DB, Cloud и т.д.)

        Returns:
            Распарсенный ответ с command, code, explanation и т.д.
        """
        system_prompt = self._build_system_prompt(context)
        
        # OpenAI-совместимый формат
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system", 
                    "content": system_prompt
                },
                {
                    "role": "user", 
                    "content": query
                }
            ],
            "temperature": 0.3,
            "max_tokens": 2048,
            "top_p": 0.9,
        }
        
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
            "HTTP-Referer": "https://rusadmin.local",  # Требуется OpenRouter
            "X-Title": "RusAdmin CLI",  # Требуется OpenRouter
        }
        
        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
                timeout=120.0
            )
            
            # Обработка ошибок
            if response.status_code == 401:
                raise RuntimeError(
                    "Неверный API ключ. "
                    "Проверьте ключ на https://openrouter.ai/keys"
                )
            elif response.status_code == 402:
                raise RuntimeError(
                    "Требуется оплата или закончились бесплатные токены. "
                    "Попробуйте другую :free модель или добавьте кредиты."
                )
            elif response.status_code == 429:
                raise RuntimeError(
                    "Превышен лимит запросов. "
                    "Подождите немного или используйте другую модель."
                )
            
            response.raise_for_status()
            result = response.json()
            
        except httpx.TimeoutException:
            raise RuntimeError(
                f"Таймаут при запросе к {self.model}. "
                "Попробуйте более быструю модель или повторите позже."
            )
        except httpx.HTTPStatusError as e:
            error_msg = self._parse_error(e)
            raise RuntimeError(f"OpenRouter API error: {error_msg}") from e
        
        return self._extract_response(result)
    
    def _extract_response(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Извлечь текст из ответа OpenRouter.
        
        Ответ в формате OpenAI:
        {
            "choices": [{"message": {"role": "assistant", "content": "..."}}]
            "usage": {...}
        }
        """
        try:
            choices = result.get("choices", [])
            if not choices:
                raise RuntimeError(f"Пустой ответ от API: {result}")
            
            content = choices[0].get("message", {}).get("content", "")
            if not content:
                raise RuntimeError("Пустой text в ответе от API")
            
            return self._parse_response(content)
            
        except (KeyError, IndexError) as e:
            raise RuntimeError(f"Неожиданный формат ответа: {result}") from e
    
    def _parse_error(self, error: httpx.HTTPStatusError) -> str:
        """Парсить ошибку API и дать полезное сообщение."""
        response = error.response
        status_code = response.status_code
        
        error_msg = f"HTTP {status_code}"
        
        try:
            error_data = response.json()
            if "error" in error_data:
                err = error_data["error"]
                if isinstance(err, dict):
                    error_msg = f"{error_msg}: {err.get('message', str(err))}"
                else:
                    error_msg = f"{error_msg}: {err}"
            elif "message" in error_data:
                error_msg = f"{error_msg}: {error_data['message']}"
            else:
                error_msg = f"{error_msg}: {error_data}"
        except:
            error_msg = f"{error_msg}: {response.text[:500]}"
        
        return error_msg
    
    def _parse_response(self, content: str) -> Dict[str, Any]:
        """Парсить текстовый ответ и извлечь structured data.
        
        Ищем:
        - Код в markdown блоках ```bash, ```python и т.д.
        - Команды shell
        - Предупреждения
        """
        result = {
            "raw": content,
            "explanation": content,
            "command": None,
            "code": None,
            "language": None,
            "warnings": [],
            "result_type": "text"
        }
        
        # Ищем кодовые блоки
        code_blocks = re.findall(
            r'```(\w+)?\s*\n(.*?)\n```', 
            content, 
            re.DOTALL
        )
        
        for lang, code in code_blocks:
            lang = (lang or "bash").lower().strip()
            code = code.strip()
            
            if not code:
                continue
            
            # Shell команды
            if lang in ("bash", "sh", "shell", "zsh", "cmd", "powershell", "ps1"):
                result["command"] = code
                result["result_type"] = "shell"
            
            # Python код
            elif lang in ("py", "python"):
                result["code"] = code
                result["language"] = "python"
                if result["result_type"] == "text":
                    result["result_type"] = "python"
            
            # PowerShell
            elif lang == "powershell":
                result["code"] = code
                result["language"] = "powershell"
                if result["result_type"] == "text":
                    result["result_type"] = "powershell"
            
            # Конфигурационные файлы
            elif lang in ("yaml", "yml", "json", "toml", "conf", "config", "ini"):
                if not result.get("code"):
                    result["code"] = code
                    result["language"] = lang
        
        # Если markdown блоков нет, ищем команды в тексте
        if not result["command"]:
            lines = content.strip().split('\n')
            for line in reversed(lines):  # С конца, часто команды в конце
                line = line.strip()
                if line.startswith('$ '):
                    # Убираем $ prompt
                    line = line[2:].strip()
                    if line:
                        result["command"] = line
                        result["result_type"] = "shell"
                        break
                
                # Прямые команды
                if self._looks_like_command(line):
                    if len(line) > 5:  # Минимальная длина
                        result["command"] = line
                        result["result_type"] = "shell"
                        break
        
        # Ищем предупреждения/опасности
        warning_patterns = [
            r'⚠️\s*(.+)',
            r'[!⚠]\s*(Внимание|Осторожно|Предупреждение|Warning|Caution)[!:]?\s*(.+)',
            r'(?:Осторожно|Внимание|Warning):\s*(.+?)(?:\n|$)',
        ]
        for pattern in warning_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            for match in matches:
                if isinstance(match, tuple):
                    match = ' '.join(filter(None, match))
                result["warnings"].append(match.strip())
        
        return result
    
    def _looks_like_command(self, line: str) -> bool:
        """Проверить, похожа ли строка на shell команду."""
        common_commands = [
            'apt', 'apt-get', 'yum', 'dnf', 'zypper', 'pacman',
            'systemctl', 'service', 'journalctl', 
            'cpconfig', 'certmgr', 'cryptcp', 'cpverify',
            'nginx', 'apachectl', 'httpd',
            'psql', 'pg_', 'createdb', 'dropdb',
            'yc', 'aws', 'az', 'gcloud', 'kubectl', 'helm',
            'docker', 'podman', 'docker-compose',
            'bash', 'sh', 'zsh', 'fish',
            'sudo', 'su', 'chmod', 'chown', 'chgrp',
            'useradd', 'usermod', 'userdel', 'groupadd', 'passwd',
            'tar', 'zip', 'unzip', 'gzip', 'bzip2', 'xz',
            'cp', 'mv', 'rm', 'mkdir', 'rmdir', 'touch', 'ln',
            'cat', 'tac', 'head', 'tail', 'less', 'more',
            'grep', 'egrep', 'fgrep', 'rg', 'ack',
            'find', 'locate', 'which', 'whereis',
            'sed', 'awk', 'cut', 'tr', 'sort', 'uniq', 'wc',
            'curl', 'wget', 'http', 'ftp',
            'ssh', 'scp', 'rsync', 'sftp',
            'git', 'hg', 'svn', 'cvs',
            'python', 'python3', 'pip', 'pip3',
            'go', 'rustc', 'cargo', 'node', 'npm', 'yarn',
            'make', 'cmake', 'gcc', 'g++', 'clang',
            'ls', 'll', 'la', 'pwd', 'cd', 'echo', 'printf',
            'mount', 'umount', 'fdisk', 'parted', 'mkfs',
            'ip', 'ifconfig', 'netstat', 'ss', 'ping', 'traceroute',
            'ufw', 'iptables', 'firewalld', 'nft',
            'openssl', 'ssh-keygen', 'gpg',
        ]
        
        first_word = line.split()[0].lower() if line.split() else ""
        return first_word in common_commands or first_word.startswith('./')


def list_free_models() -> Dict[str, str]:
    """Получить список бесплатных моделей."""
    return OpenRouterProvider.FREE_MODELS


def list_recommended_models() -> Dict[str, str]:
    """Получить список рекомендуемых моделей."""
    return OpenRouterProvider.RECOMMENDED_MODELS