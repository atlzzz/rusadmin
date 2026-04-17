"""Тесты конфигурации."""

import tempfile
from pathlib import Path

import pytest
from rusadmin.core.config import RusAdminConfig, get_config


def test_default_config():
    """Тест значений по умолчанию."""
    config = RusAdminConfig()
    
    assert config.provider == "gigachat"
    assert config.defaults.os == "astra"
    assert config.defaults.crypto == "cryptopro"


def test_config_from_yaml():
    """Тест загрузки из YAML."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write("""
provider: yandexgpt
api_key: test-key
model: yandexgpt-lite
defaults:
  os: rosa
  db: clickhouse
""")
        f.flush()
        
        config = RusAdminConfig.from_yaml(Path(f.name))
        
        assert config.provider == "yandexgpt"
        assert config.api_key == "test-key"
        assert config.model == "yandexgpt-lite"
        assert config.defaults.os == "rosa"
        assert config.defaults.db == "clickhouse"


def test_yaml_roundtrip():
    """Тест сохранения и загрузки YAML."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = Path(tmpdir) / "config.yaml"
        
        original = RusAdminConfig(
            provider="ollama",
            model="llama2",
        )
        original.to_yaml(config_path)
        
        loaded = RusAdminConfig.from_yaml(config_path)
        assert loaded.provider == "ollama"
        assert loaded.model == "llama2"
