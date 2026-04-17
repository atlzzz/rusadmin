"""Фабрика провайдеров LLM."""

from typing import Any, Dict

from rusadmin.core import RusAdminConfig
from rusadmin.providers import LLMProvider


def create_provider(config: RusAdminConfig) -> LLMProvider:
    """Создать провайдер на основе конфигурации."""
    provider_name = config.provider.lower()
    
    if provider_name == "gigachat":
        from rusadmin.providers.gigachat import GigaChatProvider
        return GigaChatProvider(
            api_key=config.api_key,
            model=config.model,
            base_url=config.base_url
        )
    
    elif provider_name == "yandexgpt":
        from rusadmin.providers.yandexgpt import YandexGPTProvider
        # Получаем дополнительные параметры из конфига
        folder_id = getattr(config, 'folder_id', None)
        return YandexGPTProvider(
            api_key=config.api_key,
            model=config.model,
            base_url=config.base_url,
            folder_id=folder_id
        )
    
    elif provider_name == "ollama":
        from rusadmin.providers.ollama import OllamaProvider
        return OllamaProvider(
            api_key=config.api_key,
            model=config.model,
            base_url=config.base_url
        )
    
    elif provider_name == "openrouter":
        from rusadmin.providers.openrouter import OpenRouterProvider
        return OpenRouterProvider(
            api_key=config.api_key,
            model=config.model,
            base_url=config.base_url
        )
    
    elif provider_name == "openai":
        from rusadmin.providers.openrouter import OpenRouterProvider
        return OpenRouterProvider(
            api_key=config.api_key,
            model=config.model,
            base_url=config.base_url or "https://api.openai.com/v1"
        )
    
    else:
        raise ValueError(f"Неизвестный провайдер: {config.provider}. "
                        f"Доступные: gigachat, yandexgpt, ollama, openrouter, openai")
