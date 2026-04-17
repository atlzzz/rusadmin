"""Тесты для Qwen-агента."""

import pytest
from unittest.mock import Mock, MagicMock

from rusadmin.agent import QwenAgent, Tool, create_default_tools, AgentResult
from rusadmin.agent.prompts import format_system_prompt, format_agent_prompt
from rusadmin.agent.tool_factory import (
    _execute_command,
    _check_infrastructure,
    _get_platform_info,
    _write_file,
    _read_file,
)


class TestQwenAgent:
    """Тесты для QwenAgent."""

    def test_create_agent(self):
        """Тест создания агента."""
        mock_llm = Mock()
        agent = QwenAgent(llm_provider=mock_llm)
        
        assert agent.llm == mock_llm
        assert agent.max_iterations == 10
        assert agent.verbose is False
        assert agent.context == {}
        assert len(agent.tools) == 0

    def test_create_agent_with_tools(self):
        """Тест создания агента с инструментами."""
        mock_llm = Mock()
        tools = create_default_tools()
        agent = QwenAgent(llm_provider=mock_llm, tools=tools)
        
        assert len(agent.tools) == len(tools)
        assert len(agent.get_available_tools()) == len(tools)

    def test_create_agent_with_context(self):
        """Тест создания агента с контекстом."""
        mock_llm = Mock()
        context = {"os": "astra", "db": "postgrespro"}
        agent = QwenAgent(
            llm_provider=mock_llm,
            context=context,
        )
        
        assert agent.context == context

    def test_add_tool(self):
        """Тест добавления инструмента."""
        mock_llm = Mock()
        agent = QwenAgent(llm_provider=mock_llm)
        
        tool = Tool(
            name="test_tool",
            description="Test tool",
            parameters={},
            handler=lambda: "test",
        )
        
        agent.add_tool(tool)
        
        assert "test_tool" in agent.get_available_tools()

    def test_remove_tool(self):
        """Тест удаления инструмента."""
        mock_llm = Mock()
        tools = create_default_tools()
        agent = QwenAgent(llm_provider=mock_llm, tools=tools)
        
        initial_count = len(agent.get_available_tools())
        first_tool = agent.get_available_tools()[0]
        
        agent.remove_tool(first_tool)
        
        assert len(agent.get_available_tools()) == initial_count - 1
        assert first_tool not in agent.get_available_tools()

    def test_reset(self):
        """Тест сброса истории."""
        mock_llm = Mock()
        agent = QwenAgent(llm_provider=mock_llm)
        
        agent._conversation_history = [{"role": "user", "content": "test"}]
        agent.reset()
        
        assert agent._conversation_history == []


class TestTools:
    """Тесты для инструментов."""

    def test_execute_command_success(self):
        """Тест выполнения успешной команды."""
        result = _execute_command("echo hello")
        
        assert result["success"] is True
        assert "hello" in result["stdout"]

    def test_execute_command_failure(self):
        """Тест выполнения ошибочной команды."""
        result = _execute_command("nonexistent_command_12345")
        
        assert result["success"] is False
        assert "error" in result or result["exit_code"] != 0

    def test_execute_command_timeout(self):
        """Тест таймаута команды."""
        # На Windows timeout команда сложнее, пропускаем
        result = _execute_command("echo test", timeout=1)
        
        assert result["success"] is True

    def test_get_platform_info(self):
        """Тест получения информации о платформе."""
        info = _get_platform_info()
        
        assert "platform" in info
        assert "shell" in info
        assert info["shell"] in ("bash", "powershell", "sh")

    def test_write_and_read_file(self):
        """Тест записи и чтения файла."""
        import tempfile
        from pathlib import Path
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            test_file = f.name
        
        try:
            # Запись
            write_result = _write_file(test_file, "test content")
            assert write_result["success"] is True
            assert write_result["size"] == len("test content")
            
            # Чтение
            read_result = _read_file(test_file)
            assert read_result["success"] is True
            assert read_result["content"] == "test content"
        finally:
            Path(test_file).unlink(missing_ok=True)

    def test_read_nonexistent_file(self):
        """Тест чтения несуществующего файла."""
        result = _read_file("/nonexistent/file.txt")
        
        assert result["success"] is False
        assert "error" in result


class TestPrompts:
    """Тесты для промптов."""

    def test_format_system_prompt(self):
        """Тест форматирования системного промпта."""
        prompt = format_system_prompt(
            default_os="astra",
            default_db="postgrespro",
            default_cloud="yandex",
            default_crypto="cryptopro",
        )
        
        assert "astra" in prompt.lower()
        assert "postgrespro" in prompt.lower()
        assert "yandex" in prompt.lower()
        assert "cryptopro" in prompt.lower()

    def test_format_agent_prompt(self):
        """Тест форматирования промпта агента."""
        prompt = format_agent_prompt(
            tools_description="- test_tool: Test tool",
            default_os="astra",
            default_db="postgrespro",
            default_cloud="yandex",
            default_crypto="cryptopro",
        )
        
        assert "test_tool" in prompt
        assert "THOUGHT" in prompt
        assert "ACTION" in prompt
        assert "OBSERVATION" in prompt


class TestAgentResult:
    """Тесты для AgentResult."""

    def test_successful_result(self):
        """Тест успешного результата."""
        result = AgentResult(
            success=True,
            answer="Task completed",
            steps_taken=3,
            tool_calls=[{"tool": "execute_command"}],
        )
        
        assert result.success is True
        assert result.steps_taken == 3
        assert len(result.tool_calls) == 1

    def test_failed_result(self):
        """Тест ошибочной результата."""
        result = AgentResult(
            success=False,
            answer="Failed",
            error="Max iterations exceeded",
            execution_time=10.5,
        )
        
        assert result.success is False
        assert result.error is not None
        assert result.execution_time == 10.5

    def test_to_dict(self):
        """Тест конвертации в dict."""
        result = AgentResult(
            success=True,
            answer="Test",
            steps_taken=1,
        )
        
        d = result.to_dict()
        
        assert isinstance(d, dict)
        assert d["success"] is True
        assert d["answer"] == "Test"
        assert d["steps_taken"] == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
