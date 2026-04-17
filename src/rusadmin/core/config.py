"""Конфигурация RusAdmin."""

import os
from pathlib import Path
from typing import Optional

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings


class RussianDefaults(BaseSettings):
    """Российская специфика по умолчанию."""
    model_config = {"extra": "allow"}
    
    os: str = Field(default="astra", description="ОС: astra, rosa, alt, redos")
    db: str = Field(default="postgrespro", description="СУБД: postgrespro, clickhouse")
    cloud: str = Field(default="yandex", description="Облако: yandex, vk, selectel")
    crypto: str = Field(default="cryptopro", description="Крипто: cryptopro, vipnet, jacarta")
    web: str = Field(default="nginx", description="Веб-сервер: nginx, apache")


class RusAdminOptions(BaseSettings):
    """Дополнительные опции."""
    model_config = {"extra": "allow"}
    
    auto_execute: bool = Field(default=False)
    confirm_dangerous: bool = Field(default=True)
    save_history: bool = Field(default=True)


class RusAdminConfig(BaseSettings):
    """Главная конфигурация RusAdmin."""
    model_config = {"extra": "allow"}
    
    # LLM провайдер
    provider: str = Field(default="yandexgpt")  # По умолчанию YandexGPT - стабильнее
    api_key: Optional[str] = Field(default=None)
    base_url: Optional[str] = Field(default=None)
    model: str = Field(default="yandexgpt-lite")
    
    # Yandex Cloud специфика
    folder_id: Optional[str] = Field(default=None, description="Yandex Cloud folder ID")
    
    # Настройки
    verbose: bool = Field(default=False)
    
    # Российская специфика
    defaults: RussianDefaults = Field(default_factory=RussianDefaults)
    options: RusAdminOptions = Field(default_factory=RusAdminOptions)
    
    @classmethod
    def from_yaml(cls, path: Path) -> "RusAdminConfig":
        """Загрузить из YAML файла."""
        if not path.exists():
            return cls()
        
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        
        return cls(**data)
    
    def to_yaml(self, path: Path) -> None:
        """Сохранить в YAML файл."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(self.model_dump(), f, allow_unicode=True, sort_keys=False)


def get_config(path: Optional[Path] = None) -> RusAdminConfig:
    """Получить конфигурацию."""
    if path:
        return RusAdminConfig.from_yaml(path)
    
    # Стандартные пути
    config_paths = [
        Path(".rusadmin.yaml"),
        Path(".rusadmin.yml"),
        Path.home() / ".config" / "rusadmin" / "config.yaml",
        Path.home() / ".rusadmin.yaml",
    ]
    
    for config_path in config_paths:
        if config_path.exists():
            return RusAdminConfig.from_yaml(config_path)
    
    # Из переменных окружения
    config = RusAdminConfig()
    if os.getenv("RUSADMIN_API_KEY"):
        config.api_key = os.getenv("RUSADMIN_API_KEY")
    if os.getenv("RUSADMIN_PROVIDER"):
        config.provider = os.getenv("RUSADMIN_PROVIDER")
    if os.getenv("RUSADMIN_MODEL"):
        config.model = os.getenv("RUSADMIN_MODEL")
    
    return config
