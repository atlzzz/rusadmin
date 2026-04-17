"""Генератор планов задач с помощью LLM."""

import json
import platform as sys_platform
import re
from typing import Any, Dict, List

from rusadmin.agent.types import Plan, Step, StepStatus, StepType


def get_platform_info() -> Dict[str, str]:
    """Определить текущую платформу и shell."""
    system = sys_platform.system().lower()
    
    if system == "windows":
        return {
            "platform": "Windows",
            "shell": "powershell",
        }
    elif system == "linux":
        # Определим дистрибутив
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


class TaskPlanner:
    """Генерирует план выполнения задачи на основе LLM."""
    
    PLANNING_PROMPT = """Ты — системный администратор в режиме планирования.
    
Пользователь дал задачу, и тебе нужно создать детальный план выполнения.

Контекст системы:
- ОС: {os}
- Платформа: {platform}
- Shell: {shell}
- БД: {db}
- Облако: {cloud}
- Крипто: {crypto}

ЗАДАЧА: {task}

Создай план в формате JSON:
{{
  "analysis": "анализ задачи и подхода",
  "steps": [
    {{
      "id": 1,
      "description": "что делать",
      "type": "command|script|config|check|verify",
      "command": "конкретная команда для {platform}",
      "expected_output": "что должно получиться",
      "rollback_command": "как откатить если ошибка (для {platform})",
      "requires_confirmation": true/false
    }}
  ],
  "risks": ["опасность 1", "опасность 2"],
  "estimated_time": "примерное время"
}}

КРИТИЧЕСКИ ВАЖНЫЕ ПРАВИЛА:
1. Платформа определяет СИНТАКСИС команд:
   - Windows → PowerShell команды (Get-Process, New-Item, Test-Path, etc)
   - Linux → Bash команды (ps, mkdir, test, etc)
2. НЕ смешивай синтаксис! Если platform=Windows, используй ТОЛЬКО PowerShell
3. Если platform=Linux, используй ТОЛЬКО bash
4. Для Windows: используй Get-Process, Select-Object, Where-Object
5. Для Linux: используй ps, grep, awk, sort
6. Для поиска процессов:
   - Windows: Get-Process | Sort-Object WorkingSet -Descending | Select-Object -First 1
   - Linux: ps aux --sort=-%mem | head -2 или ps -eo pid,comm,rss --sort=-rss | head -2
7. ВСЕГДА проверяй что команда соответствует платформе перед генерацией

Общие правила:
- Шаги должны быть атомарными (одно действие)
- Сначала проверки (CHECK), потом изменения
- Для опасных операций всегда требуй подтверждения
- Добавь rollback_command для изменений
- Используй российскую специфику (Astra, КриптоПро, yc)
"""
    
    def __init__(self, llm_provider):
        """Инициализировать планировщик.
        
        Args:
            llm_provider: Провайдер LLM (YandexGPT, OpenRouter, etc)
        """
        self.llm = llm_provider
    
    def create_plan(self, task: str, context: Dict[str, Any]) -> Plan:
        """Создать план для задачи.
        
        Args:
            task: Описание задачи
            context: Контекст (os, db, cloud, crypto)
            
        Returns:
            Plan объект с шагами
        """
        # Получаем инфо о платформе
        platform_info = get_platform_info()
        
        # Формируем промпт
        prompt = self.PLANNING_PROMPT.format(
            task=task,
            os=context.get('os', 'unknown'),
            platform=platform_info['platform'],
            shell=platform_info['shell'],
            db=context.get('db', 'unknown'),
            cloud=context.get('cloud', 'unknown'),
            crypto=context.get('crypto', 'unknown'),
        )
        
        # Запрашиваем план у LLM
        result = self.llm.generate(prompt, context)
        content = result.get('raw', result.get('explanation', ''))
        
        # Парсим JSON
        try:
            plan_data = self._extract_json(content)
        except Exception as e:
            # Fallback: создаём простой план из ответа
            return self._create_fallback_plan(task, content, context)
        
        # Создаём объекты Step
        steps = []
        for step_data in plan_data.get('steps', []):
            step = Step(
                id=step_data.get('id', len(steps) + 1),
                description=step_data.get('description', 'Unknown step'),
                type=StepType(step_data.get('type', 'command')),
                command=step_data.get('command'),
                script=step_data.get('script'),
                expected_output=step_data.get('expected_output'),
                rollback_command=step_data.get('rollback_command'),
                requires_confirmation=step_data.get('requires_confirmation', True),
                status=StepStatus.PENDING,
            )
            steps.append(step)
        
        plan = Plan(
            task=task,
            context={**context, **platform_info},  # Сохраняем платформу в контексте
            steps=steps,
        )
        
        # Добавляем метаданные анализа
        plan.analysis = plan_data.get('analysis', '')
        plan.risks = plan_data.get('risks', [])
        plan.estimated_time = plan_data.get('estimated_time', 'unknown')
        
        return plan
    
    def _extract_json(self, content: str) -> Dict:
        """Извлечь JSON из текста."""
        # Ищем JSON в блоке ```json
        json_match = re.search(r'```json\s*(.*?)\s*```', content, re.DOTALL)
        if json_match:
            return json.loads(json_match.group(1))
        
        # Ищем JSON в фигурных скобках
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            return json.loads(json_match.group(0))
        
        # Пробуем парсить весь контент
        return json.loads(content)
    
    def _create_fallback_plan(self, task: str, content: str, context: Dict[str, Any]) -> Plan:
        """Создать простой план если JSON парсинг не удался."""
        lines = content.strip().split('\n')
        steps = []
        step_id = 1
        
        for line in lines:
            line = line.strip()
            if line and line[0].isdigit() and '.' in line:
                # Похоже на нумерованный список
                desc = line.split('.', 1)[1].strip() if '.' in line else line
                steps.append(Step(
                    id=step_id,
                    description=desc,
                    type=StepType.COMMAND,
                    requires_confirmation=True,
                ))
                step_id += 1
        
        if not steps:
            # Создаём один шаг с полным текстом
            steps = [Step(
                id=1,
                description=task,
                type=StepType.COMMAND,
                requires_confirmation=True,
            )]
        
        return Plan(
            task=task,
            context=context,
            steps=steps,
            analysis=content[:500],
        )
    
    def regenerate_plan(self, plan: Plan, failed_step: Step, error: str) -> Plan:
        """Перегенерировать план после ошибки.
        
        Args:
            plan: Текущий план
            failed_step: Шаг, который не удался
            error: Описание ошибки
            
        Returns:
            Новый план с альтернативными шагами
        """
        prompt = f"""Был создан план, но шаг {failed_step.id} не удался.

Оригинальная задача: {plan.task}

Неудачный шаг: {failed_step.description}
Команда: {failed_step.command}
Ошибка: {error}

Создай альтернативный план для достижения той же цели.
Действуй более консервативно, добавь дополнительные проверки.

Формат JSON как в предыдущем запросе.
"""
        
        result = self.llm.generate(prompt, plan.context)
        content = result.get('raw', result.get('explanation', ''))
        
        try:
            plan_data = self._extract_json(content)
            # Создаём новый план
            new_plan = self.create_plan(plan.task, plan.context)
            new_plan.analysis = f"Перегенерация после ошибки: {error}\n\n{plan_data.get('analysis', '')}"
            return new_plan
        except:
            # Если не удалось - просто добавляем шаги проверки
            new_step = Step(
                id=len(plan.steps) + 1,
                description=f"Альтернатива: {failed_step.description} (обход ошибки)",
                type=StepType.COMMAND,
                requires_confirmation=True,
            )
            plan.steps.append(new_step)
            return plan
