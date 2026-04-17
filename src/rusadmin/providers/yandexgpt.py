"""YandexGPT провайдер с поддержкой OAuth и IAM."""

import time
from typing import Any, Dict, Optional

import httpx

from rusadmin.providers import LLMProvider


class YandexGPTProvider(LLMProvider):
    """Провайдер YandexGPT.
    
    Поддерживает два способа аутентификации:
    1. IAM-токен (временный, действует 12 часов) - формат: t1.xxx
    2. OAuth-токен (долгосрочный) - формат: y0.xxx
    
    Если указан OAuth, IAM получается автоматически.
    """
    
    CHAT_URL = "https://llm.api.cloud.yandex.net/foundationModels/v1/chatCompletion"
    COMPLETION_URL = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"
    IAM_URL = "https://iam.api.cloud.yandex.net/iam/v1/tokens"
    
    def __init__(
        self, 
        api_key: Optional[str], 
        model: str = "yandexgpt-lite", 
        base_url: Optional[str] = None,
        folder_id: Optional[str] = None
    ):
        super().__init__(api_key, model, base_url)
        self.folder_id = folder_id
        self._iam_token: Optional[str] = None
        self._iam_expires: float = 0
        self._is_oauth = False
        
        # Определяем тип ключа
        if api_key:
            if api_key.startswith("t1.") or len(api_key) < 50:
                # Это IAM токен
                self._iam_token = api_key
                self._iam_expires = time.time() + 36000  # ~10 часов
            else:
                # Это OAuth токен (y0.xxx)
                self._is_oauth = True
    
    def _get_iam_token(self) -> str:
        """Получить актуальный IAM токен."""
        if self._iam_token and time.time() < self._iam_expires:
            return self._iam_token
        
        if self._is_oauth and self.api_key:
            return self._exchange_oauth_for_iam()
        
        return self.api_key or ""
    
    def _exchange_oauth_for_iam(self) -> str:
        """Обменять OAuth на IAM токен."""
        if not self.api_key:
            raise ValueError("OAuth token not provided")
        
        try:
            response = httpx.post(
                self.IAM_URL,
                json={"yandexPassportOauthToken": self.api_key},
                timeout=30.0
            )
            response.raise_for_status()
            
            result = response.json()
            self._iam_token = result["iamToken"]
            self._iam_expires = time.time() + 39600  # 11 часов
            
            return self._iam_token
            
        except httpx.HTTPStatusError as e:
            error_detail = ""
            try:
                error_data = e.response.json()
                error_detail = f": {error_data.get('message', str(e))}"
            except:
                pass
            raise RuntimeError(f"Failed to exchange OAuth for IAM{error_detail}") from e
    
    def _get_headers(self) -> Dict[str, str]:
        """Получить заголовки для запроса."""
        iam = self._get_iam_token()
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {iam}",
        }
        # Folder ID нужен только если используется модель из каталога
        if self.folder_id:
            headers["x-folder-id"] = self.folder_id
        return headers
    
    def _build_model_uri(self) -> str:
        """Построить URI модели."""
        model_map = {
            "yandexgpt-lite": "yandexgpt-lite",
            "yandexgpt": "yandexgpt",
            "llama": "llama",
            "llama-lite": "llama-lite",
        }
        
        model_name = model_map.get(self.model.lower(), self.model)
        
        # Для моделей из каталога нужен folder_id
        if self.folder_id:
            return f"gpt://{self.folder_id}/{model_name}"
        
        # Для общедоступных моделей можно использовать просто имя
        return model_name
    
    def generate(self, query: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Отправить запрос к YandexGPT."""
        system_prompt = self._build_system_prompt(context)
        
        # Пробуем chatCompletion API (новый)
        payload = {
            "modelUri": self._build_model_uri(),
            "completionOptions": {
                "stream": False,
                "temperature": 0.3,
                "maxTokens": "2048",
                "reasoningOptions": {"enableReasoning": False}
            },
            "messages": [
                {"role": "system", "text": system_prompt},
                {"role": "user", "text": query}
            ]
        }
        
        headers = self._get_headers()
        url = self.base_url or self.CHAT_URL
        
        try:
            response = httpx.post(url, headers=headers, json=payload, timeout=60.0)
            
            # Если 404, пробуем старый completion API
            if response.status_code == 404 and not self.base_url:
                return self._try_completion_api(query, context, headers)
            
            response.raise_for_status()
            result = response.json()
            
        except httpx.HTTPStatusError as e:
            error_msg = self._parse_error(e)
            raise RuntimeError(f"YandexGPT API error: {error_msg}") from e
        
        # Парсим ответ
        return self._extract_response(result)
    
    def _try_completion_api(self, query: str, context: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, Any]:
        """Попробовать старый completion API."""
        system_prompt = self._build_system_prompt(context)
        
        # Старый формат использует prompt вместо messages
        prompt_text = f"{system_prompt}\n\nПользователь: {query}\n\nАссистент:"
        
        payload = {
            "modelUri": self._build_model_uri(),
            "prompt": {
                "text": prompt_text,
                "options": {"maxTokens": 2048, "temperature": 0.3}
            }
        }
        
        try:
            response = httpx.post(self.COMPLETION_URL, headers=headers, json=payload, timeout=60.0)
            response.raise_for_status()
            
            result = response.json()
            return self._extract_response(result)
            
        except httpx.HTTPStatusError as e:
            error_msg = self._parse_error(e)
            raise RuntimeError(f"YandexGPT completion API error: {error_msg}") from e
    
    def _extract_response(self, result: Dict) -> Dict[str, Any]:
        """Извлечь текст из ответа YandexGPT."""
        if "result" not in result:
            raise RuntimeError(f"Unexpected response format: {result.keys()}")
        
        result_data = result["result"]
        alternatives = result_data.get("alternatives", [])
        
        if not alternatives:
            raise RuntimeError("Empty response from YandexGPT (no alternatives)")
        
        # Для chatCompletion используется message.text
        # Для completion используется message.text или просто text
        first_alt = alternatives[0]
        
        if "message" in first_alt:
            content = first_alt["message"]["text"]
        elif "text" in first_alt:
            content = first_alt["text"]
        else:
            raise RuntimeError(f"Unknown response format: {first_alt.keys()}")
        
        return self._parse_response(content)
    
    def _parse_error(self, error: httpx.HTTPStatusError) -> str:
        """Парсить ошибку API."""
        response = error.response
        error_msg = f"HTTP {response.status_code}"
        
        try:
            error_data = response.json()
            if "message" in error_data:
                error_msg = f"{error_msg}: {error_data['message']}"
            elif "error" in error_data:
                error_msg = f"{error_msg}: {error_data['error']}"
            else:
                error_msg = f"{error_msg}: {error_data}"
        except:
            error_msg = f"{error_msg}: {response.text[:500]}"
        
        return error_msg
    
    def _parse_response(self, content: str) -> Dict[str, Any]:
        """Парсить текстовый ответ."""
        result = {
            "raw": content,
            "explanation": content,
            "command": None,
            "code": None,
            "language": None,
            "warnings": [],
            "result_type": "text"
        }
        
        import re
        
        # Ищем код в markdown блоках
        code_blocks = re.findall(r'```(\w+)?\s*\n(.*?)\n```', content, re.DOTALL)
        
        for lang, code in code_blocks:
            lang = (lang or "bash").lower().strip()
            code = code.strip()
            
            if lang in ("bash", "sh", "shell", "zsh"):
                result["command"] = code
                result["result_type"] = "shell"
            elif lang == "powershell":
                result["code"] = code
                result["language"] = "powershell"
                if not result.get("result_type") or result["result_type"] == "text":
                    result["result_type"] = "powershell"
            elif lang in ("py", "python"):
                result["code"] = code
                result["language"] = "python"
                if not result.get("result_type") or result["result_type"] == "text":
                    result["result_type"] = "python"
            elif lang in ("json", "yaml", "yml", "conf"):
                if not result.get("code"):
                    result["code"] = code
                    result["language"] = lang
        
        # Если команда в тексте без markdown иногда попадается
        if not result["command"]:
            lines = content.strip().split('\n')
            for line in reversed(lines):
                line = line.strip()
                if any(line.startswith(cmd) for cmd in [
                    'apt ', 'yum ', 'dnf ', 'systemctl ', 'service ', 
                    'cpconfig ', 'certmgr ', 'nginx ', 'postgres', 
                    'yc ', 'docker ', 'kubectl ', 'helm ', 'python ',
                    'bash ', 'sh ', 'sudo ', 'chmod ', 'chown ', 
                    'useradd ', 'groupadd ', 'tar ', 'unzip ',
                    'cp ', 'mv ', 'rm ', 'mkdir ', 'cat ', 'grep ',
                    'find ', 'sed ', 'awk ', 'curl ', 'wget ',
                    'csptest ', 'cryptcp ', 'certmgr ', 'cpverify '
                ]):
                    if len(line) > 5:  # Минимальная длина команды
                        result["command"] = line
                        result["result_type"] = "shell"
                        break
        
        return result
