"""Qwen-агент с циклом Thought → Action → Observation."""

import json
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown

from rusadmin.agent.prompts import format_agent_prompt
from rusadmin.agent.types import StepResult

console = Console()


# ============================================================================
# ОПРЕДЕЛЕНИЕ ИНСТРУМЕНТА (TOOL)
# ============================================================================

@dataclass
class Tool:
    """Описание инструмента для агента."""
    name: str
    description: str
    parameters: Dict[str, Any]  # JSON Schema параметров
    handler: Callable  # Функция выполнения
    
    def to_schema(self) -> Dict[str, Any]:
        """Сформировать JSON Schema для OpenAI-compatible API."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": self.parameters,
                    "required": list(self.parameters.keys()),
                }
            }
        }
    
    def to_description(self) -> str:
        """Сформировать текстовое описание для промпта."""
        params = ", ".join(self.parameters.keys())
        return f"- **{self.name}**: {self.description}\n  Параметры: {params}"


# ============================================================================
# РЕЗУЛЬТАТ РАБОТЫ АГЕНТА
# ============================================================================

@dataclass
class AgentResult:
    """Результат работы агента."""
    success: bool
    answer: str
    steps_taken: int = 0
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    error: Optional[str] = None
    execution_time: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "answer": self.answer,
            "steps_taken": self.steps_taken,
            "tool_calls": self.tool_calls,
            "error": self.error,
            "execution_time": self.execution_time,
        }


# ============================================================================
# QWEN АГЕНТ
# ============================================================================

class QwenAgent:
    """Интеллектуальный агент с циклом Thought → Action → Observation.
    
    Работает по принципу ReAct (Reasoning + Acting):
    1. Получает задачу от пользователя
    2. Думает (Thought) — анализирует ситуацию
    3. Действует (Action) — вызывает инструмент
    4. Наблюдает (Observation) — анализирует результат
    5. Повторяет 2-4 пока задача не решена
    6. Возвращает финальный ответ
    """
    
    def __init__(
        self,
        llm_provider,
        tools: List[Tool] = None,
        max_iterations: int = 10,
        verbose: bool = False,
        context: Dict[str, Any] = None,
    ):
        """Инициализировать агент.
        
        Args:
            llm_provider: Провайдер LLM (OpenRouter, YandexGPT, etc)
            tools: Список доступных инструментов
            max_iterations: Максимум итераций цикла
            verbose: Подробный вывод отладки
            context: Контекст (os, db, cloud, crypto)
        """
        self.llm = llm_provider
        self.tools = tools or []
        self.max_iterations = max_iterations
        self.verbose = verbose
        self.context = context or {}
        
        # Создаём tools index
        self._tools_map = {tool.name: tool for tool in self.tools}
        
        # История разговора
        self._conversation_history: List[Dict[str, str]] = []
    
    def run(self, task: str) -> AgentResult:
        """Запустить агент с задачей.
        
        Args:
            task: Описание задачи
            
        Returns:
            AgentResult с результатом
        """
        start_time = time.time()
        
        console.print(Panel(
            f"[bold cyan]{task}[/]",
            title="🤖 Запуск агента",
            border_style="blue"
        ))
        
        # Формируем системный промпт
        tools_desc = "\n".join(tool.to_description() for tool in self.tools)
        system_prompt = format_agent_prompt(
            tools_description=tools_desc,
            default_os=self.context.get("os", "astra"),
            default_db=self.context.get("db", "postgrespro"),
            default_cloud=self.context.get("cloud", "yandex"),
            default_crypto=self.context.get("crypto", "cryptopro"),
        )
        
        # Инициализируем историю
        self._conversation_history = [
            {"role": "system", "content": system_prompt}
        ]
        
        # Добавляем задачу
        self._conversation_history.append({
            "role": "user",
            "content": task
        })
        
        # Цикл агента
        iteration = 0
        tool_calls_log = []
        
        while iteration < self.max_iterations:
            iteration += 1
            
            if self.verbose:
                console.print(f"[dim]🔄 Итерация {iteration}/{self.max_iterations}[/]")
            
            # Получаем ответ от LLM
            llm_response = self._call_llm()
            
            if self.verbose:
                console.print(f"[dim]📝 Ответ LLM: {llm_response[:200]}...[/]")
            
            # Парсим ответ
            parsed = self._parse_response(llm_response)
            
            if parsed["type"] == "final_answer":
                # Задача решена
                execution_time = time.time() - start_time
                
                console.print(Panel(
                    Markdown(parsed["content"]),
                    title="✅ Ответ агента",
                    border_style="green"
                ))
                
                return AgentResult(
                    success=True,
                    answer=parsed["content"],
                    steps_taken=iteration,
                    tool_calls=tool_calls_log,
                    execution_time=execution_time,
                )
            
            elif parsed["type"] == "action":
                # Нужно выполнить действие
                tool_name = parsed["tool_name"]
                tool_input = parsed["tool_input"]
                
                console.print(f"[yellow]🔧 Вызов: {tool_name}[/]")
                if self.verbose:
                    console.print(f"[dim]   Вход: {json.dumps(tool_input, ensure_ascii=False)}[/]")
                
                # Выполняем действие
                observation = self._execute_tool(tool_name, tool_input)
                
                tool_calls_log.append({
                    "tool": tool_name,
                    "input": tool_input,
                    "observation": observation,
                })
                
                # Добавляем в историю
                self._conversation_history.append({
                    "role": "assistant",
                    "content": llm_response
                })
                
                self._conversation_history.append({
                    "role": "user",
                    "content": f"OBSERVATION: {observation}"
                })
                
                if self.verbose:
                    console.print(f"[dim]👁️ Наблюдение: {observation[:200]}...[/]")
            
            else:
                # Неизвестный тип ответа — считаем финальным ответом
                if self.verbose:
                    console.print(f"[yellow]⚠️ Неизвестный тип, считаем ответом[/]")
                    console.print(f"[dim]{llm_response[:300]}...[/]")

                execution_time = time.time() - start_time

                console.print(Panel(
                    Markdown(parsed.get("content", llm_response)),
                    title="✅ Ответ агента",
                    border_style="green"
                ))

                return AgentResult(
                    success=True,
                    answer=parsed.get("content", llm_response),
                    steps_taken=iteration,
                    tool_calls=tool_calls_log,
                    execution_time=execution_time,
                )
        
        # Превышено максимальное число итераций
        execution_time = time.time() - start_time
        
        console.print(f"[yellow]⚠️ Превышено число итераций ({self.max_iterations})[/]")
        
        return AgentResult(
            success=False,
            answer="Агент не смог завершить задачу за отведённое число итераций.",
            steps_taken=iteration,
            tool_calls=tool_calls_log,
            error="Max iterations exceeded",
            execution_time=execution_time,
        )
    
    def _call_llm(self) -> str:
        """Вызвать LLM с текущей историей."""
        try:
            # Используем провайдер для генерации
            # Предполагаем что провайдер имеет метод generate_with_history
            if hasattr(self.llm, "generate_with_history"):
                result = self.llm.generate_with_history(
                    messages=self._conversation_history
                )
            else:
                # Fallback: генерируем без истории
                result = self.llm.generate(
                    query=self._conversation_history[-1]["content"],
                    context=self.context
                )
            
            return result.get("raw", result.get("explanation", ""))
            
        except Exception as e:
            console.print(f"[red]❌ Ошибка вызова LLM: {e}[/]")
            raise
    
    def _parse_response(self, response: str) -> Dict[str, Any]:
        """Распарсить ответ от LLM.

        Returns:
            Dict с полями:
            - type: "action" | "final_answer" | "unknown"
            - tool_name: имя инструмента (если action)
            - tool_input: JSON с параметрами (если action)
            - content: текст ответа (если final_answer)
        """
        response = response.strip()

        if not response:
            return {
                "type": "unknown",
                "content": "Пустой ответ от LLM"
            }

        # 1. Ищем FINAL ANSWER (разные варианты написания)
        final_patterns = [
            r"FINAL ANSWER:\s*(.+)",
            r"final answer:\s*(.+)",
            r"Ответ:\s*(.+)",
        ]
        for pattern in final_patterns:
            final_match = re.search(pattern, response, re.DOTALL | re.IGNORECASE)
            if final_match:
                content = final_match.group(1).strip()
                return {
                    "type": "final_answer",
                    "content": content
                }

        # 2. Ищем ACTION + ACTION_INPUT (разные форматы)
        # Формат: ACTION: tool_name\nACTION_INPUT: {...}
        action_match = re.search(
            r"ACTION:\s*`?(\S+)`?\s*\n\s*ACTION INPUT:\s*({.*?})\s*$",
            response, re.DOTALL | re.IGNORECASE
        )
        if action_match:
            return self._build_action_result(action_match.group(1).strip('`'), action_match.group(2))

        # Формат без markdown
        action_match2 = re.search(
            r"ACTION:\s*(\S+)\s+ACTION INPUT:\s*({.*?})\s*$",
            response, re.DOTALL | re.IGNORECASE
        )
        if action_match2:
            return self._build_action_result(action_match2.group(1), action_match2.group(2))

        # Формат с json блоком
        action_match3 = re.search(
            r"ACTION:\s*`?(\S+)`?.*?```json\s*({.*?})\s*```",
            response, re.DOTALL | re.IGNORECASE
        )
        if action_match3:
            return self._build_action_result(action_match3.group(1).strip('`'), action_match3.group(2))

        # Просто ACTION без input (используем пустой dict)
        action_only = re.search(r"ACTION:\s*`?(\S+)`?", response, re.IGNORECASE)
        if action_only:
            return {
                "type": "action",
                "tool_name": action_only.group(1).strip('`'),
                "tool_input": {}
            }

        # 3. Формат OpenAI function call JSON
        func_match = re.search(r"```json\s*({.*?})\s*```", response, re.DOTALL)
        if func_match:
            try:
                func_data = json.loads(func_match.group(1))
                if "name" in func_data and "arguments" in func_data:
                    return {
                        "type": "action",
                        "tool_name": func_data["name"],
                        "tool_input": func_data["arguments"]
                    }
            except json.JSONDecodeError:
                pass

        # 4. Если ответ длинный (>100 символов) и нет маркеров — скорее всего это финальный ответ
        if len(response) > 100:
            return {
                "type": "final_answer",
                "content": response
            }

        # 5. Полный fallback — считаем финальным ответом
        return {
            "type": "final_answer",
            "content": response
        }

    def _build_action_result(self, tool_name: str, json_str: str) -> Dict[str, Any]:
        """Построить результат action из имени инструмента и JSON строки."""
        # Очистка от markdown
        json_str = re.sub(r'^```\w*\s*', '', json_str)
        json_str = re.sub(r'\s*```$', '', json_str).strip()

        try:
            tool_input = json.loads(json_str)
            return {
                "type": "action",
                "tool_name": tool_name,
                "tool_input": tool_input if isinstance(tool_input, dict) else {}
            }
        except json.JSONDecodeError:
            # Пробуем извлечь JSON
            json_match = re.search(r'\{.*\}', json_str, re.DOTALL)
            if json_match:
                try:
                    return {
                        "type": "action",
                        "tool_name": tool_name,
                        "tool_input": json.loads(json_match.group(0))
                    }
                except:
                    pass
            # Fallback — пустой input
            return {
                "type": "action",
                "tool_name": tool_name,
                "tool_input": {}
            }
    
    def _execute_tool(self, tool_name: str, tool_input: Dict[str, Any]) -> str:
        """Выполнить инструмент и вернуть observation.
        
        Args:
            tool_name: Имя инструмента
            tool_input: Параметры
            
        Returns:
            Строка с результатом выполнения
        """
        tool = self._tools_map.get(tool_name)
        if not tool:
            return f"ERROR: Инструмент '{tool_name}' не найден. Доступные: {', '.join(self._tools_map.keys())}"
        
        try:
            # Вызываем handler инструмента
            result = tool.handler(**tool_input)
            
            # Преобразуем результат в строку
            if isinstance(result, str):
                return result
            elif isinstance(result, dict):
                return json.dumps(result, ensure_ascii=False, indent=2)
            else:
                return str(result)
                
        except Exception as e:
            error_msg = f"ERROR при выполнении {tool_name}: {str(e)}"
            console.print(f"[red]{error_msg}[/]")
            return error_msg
    
    def chat(self, initial_message: str = None) -> None:
        """Интерактивный чат с агентом.
        
        Args:
            initial_message: Начальное сообщение (опционально)
        """
        from rich.prompt import Prompt
        
        if initial_message:
            self._conversation_history.append({
                "role": "user",
                "content": initial_message
            })
        
        console.print(Panel(
            "[bold green]Интерактивный режим агента[/]\n"
            "Напишите 'exit' или 'quit' для выхода\n"
            "Напишите 'reset' для сброса контекста",
            title="💬 Чат",
            border_style="green"
        ))
        
        while True:
            try:
                user_input = Prompt.ask("\n[bold blue]Вы[/bold blue]")
                
                if user_input.lower() in ("exit", "quit", "выход"):
                    break
                
                if user_input.lower() == "reset":
                    self._conversation_history = []
                    console.print("[yellow]🔄 Контекст сброшен[/]")
                    continue
                
                # Запускаем агент с сообщением
                result = self.run(user_input)
                
                if not result.success:
                    console.print(f"[yellow]⚠️ {result.error or 'Не удалось выполнить'}[/]")
                
            except KeyboardInterrupt:
                console.print("\n[yellow]⏹️ Прервано[/]")
                break
            except Exception as e:
                console.print(f"[red]❌ Ошибка: {e}[/]")
    
    def reset(self) -> None:
        """Сбросить историю разговора."""
        self._conversation_history = []
    
    def add_tool(self, tool: Tool) -> None:
        """Добавить новый инструмент.
        
        Args:
            tool: Инструмент для добавления
        """
        self.tools.append(tool)
        self._tools_map[tool.name] = tool
    
    def remove_tool(self, tool_name: str) -> bool:
        """Удалить инструмент.
        
        Args:
            tool_name: Имя инструмента
            
        Returns:
            True если удалён, False если не найден
        """
        if tool_name in self._tools_map:
            tool = self._tools_map.pop(tool_name)
            self.tools.remove(tool)
            return True
        return False
    
    def get_available_tools(self) -> List[str]:
        """Вернуть список доступных инструментов."""
        return list(self._tools_map.keys())
