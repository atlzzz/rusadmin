"""Фабрика инструментов для Qwen-агента.

Преобразует InfrastructureChecker и другие функции в Tool объекты
для использования в агентном режиме.
"""

import json
import platform as sys_platform
import subprocess
from typing import Any, Callable, Dict, List, Optional

from rusadmin.agent.qwen_agent import Tool
from rusadmin.agent.tools import (
    AVAILABLE_CHECKERS,
    run_checks,
    InfrastructureChecker,
)


# ============================================================================
# ВСТРОЕННЫЕ ИНСТРУМЕНТЫ
# ============================================================================

def _execute_command(command: str, timeout: int = 30) -> Dict[str, Any]:
    """Выполнить shell команду.
    
    Args:
        command: Команда для выполнения
        timeout: Таймаут в секундах
        
    Returns:
        Dict с результатом выполнения
    """
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        
        return {
            "success": result.returncode == 0,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "exit_code": result.returncode,
        }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "error": f"Таймаут ({timeout}с)",
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
        }


def _check_infrastructure(component: str) -> Dict[str, Any]:
    """Проверить компонент инфраструктуры.
    
    Args:
        component: Имя компонента (system, cryptopro, astra_linux, yandex_cloud, postgrespro, nginx)
        
    Returns:
        Dict с результатом проверки
    """
    context = {}
    results = run_checks([component], context)
    
    if component not in results:
        return {
            "success": False,
            "error": f"Компонент '{component}' не найден. Доступные: {', '.join(AVAILABLE_CHECKERS.keys())}"
        }
    
    check_result = results[component]
    
    return {
        "success": check_result.success,
        "message": check_result.message,
        "details": check_result.details,
        "remediation": check_result.remediation,
        "severity": check_result.severity,
    }


def _get_platform_info() -> Dict[str, str]:
    """Получить информацию о платформе.
    
    Returns:
        Dict с информацией о платформе
    """
    system = sys_platform.system().lower()
    
    if system == "windows":
        return {
            "platform": "Windows",
            "shell": "powershell",
        }
    elif system == "linux":
        try:
            with open("/etc/os-release") as f:
                content = f.read().lower()
                if "astra" in content:
                    distro = "astra"
                elif "rosa" in content:
                    distro = "rosa"
                elif "alt" in content:
                    distro = "alt"
                else:
                    distro = "linux"
        except:
            distro = "linux"
        
        return {
            "platform": f"Linux ({distro})",
            "shell": "bash",
        }
    else:
        return {
            "platform": system.capitalize(),
            "shell": "sh",
        }


def _write_file(path: str, content: str) -> Dict[str, Any]:
    """Записать содержимое в файл.
    
    Args:
        path: Путь к файлу
        content: Содержимое файла
        
    Returns:
        Dict с результатом операции
    """
    try:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        return {
            "success": True,
            "message": f"Файл записан: {path}",
            "path": path,
            "size": len(content),
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
        }


def _read_file(path: str) -> Dict[str, Any]:
    """Прочитать содержимое файла.
    
    Args:
        path: Путь к файлу
        
    Returns:
        Dict с содержимым файла
    """
    try:
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        return {
            "success": True,
            "content": content,
            "path": path,
            "size": len(content),
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
        }


# ============================================================================
# ОПРЕДЕЛЕНИЯ ИНСТРУМЕНТОВ
# ============================================================================

# 1. Выполнение команды
TOOL_EXECUTE_COMMAND = Tool(
    name="execute_command",
    description="Выполнить shell команду (bash/PowerShell). Используй для запуска команд, проверки сервисов, установки пакетов и т.д.",
    parameters={
        "command": {
            "type": "string",
            "description": "Команда для выполнения. Синтаксис зависит от платформы (bash для Linux, PowerShell для Windows).",
        },
        "timeout": {
            "type": "integer",
            "description": "Таймаут в секундах (по умолчанию 30). Для долгих команд укажи больше.",
        },
    },
    handler=_execute_command,
)


# 2. Проверка инфраструктуры
TOOL_CHECK_INFRASTRUCTURE = Tool(
    name="check_infrastructure",
    description="Проверить состояние компонента инфраструктуры. Используй для проверки установки и работоспособности ПО.",
    parameters={
        "component": {
            "type": "string",
            "enum": list(AVAILABLE_CHECKERS.keys()),
            "description": "Имя компонента: system (общая инфо), cryptopro, astra_linux, yandex_cloud, postgrespro, nginx",
        },
    },
    handler=_check_infrastructure,
)


# 3. Информация о платформе
TOOL_PLATFORM_INFO = Tool(
    name="get_platform_info",
    description="Получить информацию о текущей платформе: ОС, дистрибутив, shell. Используй в начале для понимания окружения.",
    parameters={},  # Без параметров
    handler=_get_platform_info,
)


# 4. Запись файла
TOOL_WRITE_FILE = Tool(
    name="write_file",
    description="Записать содержимое в файл. Используй для создания конфигов, скриптов, отчётов.",
    parameters={
        "path": {
            "type": "string",
            "description": "Путь к файлу (абсолютный или относительный)",
        },
        "content": {
            "type": "string",
            "description": "Содержимое файла",
        },
    },
    handler=_write_file,
)


# 5. Чтение файла
TOOL_READ_FILE = Tool(
    name="read_file",
    description="Прочитать содержимое файла. Используй для чтения конфигов, логов, скриптов.",
    parameters={
        "path": {
            "type": "string",
            "description": "Путь к файлу для чтения",
        },
    },
    handler=_read_file,
)


# ============================================================================
# ФАБРИКА ИНСТРУМЕНТОВ
# ============================================================================

def create_default_tools() -> List[Tool]:
    """Создать набор инструментов по умолчанию.
    
    Returns:
        Список инструментов для агента
    """
    return [
        TOOL_EXECUTE_COMMAND,
        TOOL_CHECK_INFRASTRUCTURE,
        TOOL_PLATFORM_INFO,
        TOOL_WRITE_FILE,
        TOOL_READ_FILE,
    ]


def create_custom_tool(
    name: str,
    description: str,
    parameters: Dict[str, Any],
    handler: Callable,
) -> Tool:
    """Создать кастомный инструмент.
    
    Args:
        name: Имя инструмента
        description: Описание
        parameters: JSON Schema параметров
        handler: Функция выполнения
        
    Returns:
        Tool объект
    """
    return Tool(
        name=name,
        description=description,
        parameters=parameters,
        handler=handler,
    )


def get_tools_description_for_prompt(tools: List[Tool]) -> str:
    """Сформировать описание инструментов для промпта.
    
    Args:
        tools: Список инструментов
        
    Returns:
        Текстовое описание для системного промпта
    """
    lines = []
    for tool in tools:
        lines.append(tool.to_description())
    return "\n".join(lines)


# ============================================================================
# СПИСОК ВСЕХ ДОСТУПНЫХ ИНСТРУМЕНТОВ (для экспорта)
# ============================================================================

ALL_TOOLS = {
    "execute_command": TOOL_EXECUTE_COMMAND,
    "check_infrastructure": TOOL_CHECK_INFRASTRUCTURE,
    "get_platform_info": TOOL_PLATFORM_INFO,
    "write_file": TOOL_WRITE_FILE,
    "read_file": TOOL_READ_FILE,
}
